
experiment_type = 2; % either 1 or 2, see below

figure_index = 21;

indg = 2; % index of graph instance

R0_exp = (13/(4/2))^(1/6) * sqrt(2);
xy = rand2Dgrid([4,5], 0.8); % comment this out if want to run experiment on the same instance


NNodes = size(xy, 1);
[wG, Adj] = UnitDiskGraph(xy/R0_exp);
[wG_FB, Adj_FB] = UnitDiskGraph(xy);

% different possible experiment_type
EVOL_Inf_Blockade = 1; % evolve with blockade and optimize MIS Hamiltonian
EVOL_Finite_Blockade = 2; % evolve with Rydberg Hamiltonian, but optimize MIS

%%
if ~exist('expmv','file')
    addpath('expmv_lib');
end
%% plotting graph

figure(1);
subplot(1,2,1);
gplot(Adj, xy, 'o-');
set(gca,'xlim',[-0.5,4.5],'ylim',[-0.5,5.5]);
title('original UD graph')

subplot(1,2,2);
gplot(Adj_FB, xy, 'o-');
title('graph ignoring diagonal edges')
set(gca,'xlim',[-0.5,4.5],'ylim',[-0.5,5.5]);


%% Setting up Hamiltonians, ground state projectors, etc.

switch experiment_type
    case EVOL_Inf_Blockade
        tic;
        [HamIS, HamB_Ryd, independentSets] = CreateHams_MIS_long_range(xy/R0_exp);
        toc;

        dimIS = length(HamIS);
        MISsize = max(HamIS);
        PrGS = HamIS == MISsize;
        Pr1E = (HamIS == (MISsize-1)); % projector onto first excited states

        fprintf('MIS size = %d\n', MISsize);
        fprintf('Ground state degen = %d\n', nnz(PrGS)); % typically instances with unique ground state are harder
        fprintf('IS space dimension = %d\n', dimIS);

    case EVOL_Finite_Blockade
        % FB = finite blockade

        tic;
        [HamC_FB, HamB_Ryd_FB, states_FB] = CreateHams_MIS_long_range(xy);
        toc;

        for ind = 1:length(HamB_Ryd_FB)
            HamB_Ryd_FB(ind, ind) = HamB_Ryd_FB(ind, ind)  * R0_exp^6;
        end
        
        dimFB = length(HamB_Ryd_FB);


        HamNN_int = nan(dimFB,1);
        for ind = 1:dimFB
            x = states_FB(ind,:);
            HamNN_int(ind) = x * Adj * x' / 2;
        end

        HamISred_FB = HamC_FB - HamNN_int;
        
        MISsize = max(HamISred_FB);
        PrGS = HamISred_FB == MISsize;
        Pr1E = (HamISred_FB == (MISsize-1)); % projector onto first excited states
        
        PrBV = HamNN_int > 0;

        fprintf('MIS size = %d\n', MISsize);
        fprintf('Ground state degen = %d\n', nnz(PrGS)); % typically instances with unique ground state are harder
        fprintf('Hilbert space dimension = %d\n', dimFB);
end




%% set up optimization

options = optimoptions('fminunc', 'GradObj', 'on', 'Display', 'off', ...
    'TolFun', 1e-6, 'TolX',1e-6, 'Algorithm', 'quasi-newton',...
    'MaxFunEvals', Inf, 'MaxIter', Inf);

myPs = 1:10;

% %% plot the graph and ground state just for fun
% figure(figure_index+2)
% gplot(Adj, xy, 'o-')
% MIS = independentSets(find(PrGS,1,'first'),:);
% hold on
% plot(xy(MIS,1), xy(MIS, 2), '.k','markersize',40)
% hold off, grid on
% set(gca,'xlim',[-0.5,4.5],'ylim',[-0.5,4.5]);
% title('Graph and excited nodes (black) in ground state')

%% simulate QAOA and optimize
load('paramGuess_SqLat_3x4_f0.80_BR1.937.mat','paramG1')

ratioOut = nan(length(myPs), 1);
paramOut = cell(length(myPs),1);
overlapsOut = nan(length(myPs), 2);
exitflag = nan(length(myPs), 1);
realTime = nan(length(myPs), 1);
output = cell(length(myPs),1);
nFuncEval = nan(length(myPs), 1);
popuBV = nan(length(myPs), 1);

for indp = 1:length(myPs)
    p = myPs(indp);
    
    switch experiment_type
        case EVOL_Inf_Blockade
            MISQAOA_fun = @(param) MISQAOAGradExt(p, -HamIS, HamIS, HamB_Ryd, param);
        case EVOL_Finite_Blockade
            MISQAOA_fun = @(param) MISQAOAGradExt(p, -HamISred_FB, HamC_FB, HamB_Ryd_FB, param);
        otherwise
            error('Invalid experiment type %d', experiment_type);
    end
    

    if p <= 10
%         gammas = [1.75, -1.75]'; betas = [0.2, 1, 0.4]';
        param0 = paramG1{p};
    else
        prev_P = myPs(indp-1);
        prev_gammas = paramOut{indp-1}(1:prev_P-1);
        prev_betas = paramOut{indp-1}(prev_P:2*prev_P-1);

        if prev_P > 1
            gammas = interp1(linspace(0,1,prev_P-1), prev_gammas, linspace(0,1,p-1))';
            betas = interp1(linspace(0,1,prev_P), prev_betas, linspace(0,1,p))';
        else
            gammas = ones(p-1, 1)*prev_gammas;
            betas = ones(p, 1)*prev_betas;
        end
        param0 = [gammas;betas];
    end

    tic;
    [paramOut{indp}, fmax, exitflag(indp), output{indp}] = fminunc(MISQAOA_fun, param0, options);
    
    realTime(indp) = toc;
    nFuncEval(indp) = output{indp}.funcCount;
    
    fprintf('Done with p=%d, #iter=%d, #fEval=%d, time = %0.2f sec\n', p, ...
        output{indp}.iterations, output{indp}.funcCount, realTime(indp));
    %%
    ratioOut(indp) = -fmax/MISsize;
    if experiment_type == EVOL_Inf_Blockade
        [~, psiout] = MISQAOA(p, HamIS, HamB_Ryd, paramOut{indp});
    else
        [~, psiout] = MISQAOA(p, HamC_FB, HamB_Ryd_FB, paramOut{indp});
        popuBV(indp) = sum(abs(psiout(PrBV)).^2);
    end
    
    overlapsOut(indp, :) = [sum(abs(psiout(PrGS)).^2), sum(abs(psiout(Pr1E)).^2)];
    
    %%
    figure(figure_index)
    subplot(2,1,1);
    semilogy(myPs, 1-ratioOut,'o-');
    xlabel('p');
    ylabel('1-ratio');
    grid on

    subplot(2,1,2);
    plot(myPs, overlapsOut, 'o-');
    grid on
    xlabel('p');
    ylabel('overlaps with eigenstates');
    legend('Ground','1st Excited','location','northwest');

    %%
    pause(0.5)
end

%% plot the optimal QAOA parameters

figure(figure_index+1);
clf
for indp = 1:length(myPs)
    
    p = myPs(indp);
    if isempty(paramOut{indp})
        continue
    end
    subplot(2,5,indp)
    plot(linspace(0,1,p-1), paramOut{indp}(1:p-1), 'o--'); %gamma
    hold on
    plot(linspace(0,1,p), paramOut{indp}(p:end), 'o--'); %beta
    hold off, grid on
    title(sprintf('p=%d', p))
end


%%
SAVEFILE = sprintf('Test_QAOA_Blockade_g%d_exp%d_useParamG1.mat',indg, experiment_type);
fprintf('Saving to %s\n', SAVEFILE)
if experiment_type == EVOL_Inf_Blockade
    save(SAVEFILE,'myPs','ratioOut','paramOut','overlapsOut','exitflag',...
        'realTime','nFuncEval','MISsize');
else
    save(SAVEFILE,'myPs','ratioOut','paramOut','overlapsOut','exitflag',...
        'realTime','nFuncEval','MISsize', 'popuBV');
end


%% apply Inf Block param to FB

if experiment_type == EVOL_Finite_Blockade % experiment_type = 2
    otherfilename = sprintf('Test_QAOA_Blockade_g%d_exp1_useParamG1.mat', indg);
    if ~exist(otherfilename,'file')
        return
    end

    fprintf('Applying Inf blockade param to FB\n');
    f1 = load(otherfilename);
    ratioAtInfBlockParam = nan(10,1);
    popuBVAtInfBlock = nan(10,1);
    for p = 1:10
        tic;
        [~, psiout] = MISQAOA(p, HamC_FB, HamB_Ryd_FB, f1.paramOut{indp});
        ratioAtInfBlockParam(p) = real(psiout'*(HamISred_FB.*psiout))/MISsize;
        popuBVAtInfBlock(p) = sum(abs(psiout(PrBV)).^2);
        fprintf('Done with p=%d after %0.2f sec\n', p, toc);
    end
    save(sprintf('Test_QAOA_Blockade_g%d_cross.mat', indg),'ratioAtInfBlockParam');
else % experiment_type = 1
    otherfilename = sprintf('Test_QAOA_Blockade_g%d_exp2_useParamG1.mat', indg);
    if ~exist(otherfilename,'file')
        return
    end

    fprintf('Applying Finite blockade param to IB\n');
    f1 = load(otherfilename);
    ratioAtFinBlockParam = nan(10,1);
    for p = 1:10
        tic;
        [~, psiout] = MISQAOA(p, HamIS, HamB_Ryd, f1.paramOut{indp});
        ratioAtFinBlockParam(p) = real(psiout'*(HamIS.*psiout))/MISsize;
        fprintf('Done with p=%d after %0.2f sec\n', p, toc);
    end
    save(sprintf('Test_QAOA_Blockade_g%d_cross2.mat', indg),'ratioAtFinBlockParam');
end