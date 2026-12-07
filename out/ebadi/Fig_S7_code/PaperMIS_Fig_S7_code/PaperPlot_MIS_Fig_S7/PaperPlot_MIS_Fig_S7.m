
%% Making SI Figure S7 

indg = 3;
f1 = load(sprintf('Test_QAOA_Blockade_g%d_exp1_useParamG1.mat', indg));
f2 = load(sprintf('Test_QAOA_Blockade_g%d_exp2_useParamG1.mat', indg));
load(sprintf('Test_QAOA_Blockade_g%d_cross.mat', indg), 'ratioAtInfBlockParam');

figure(1);
clf
fw = 8; fh = 5;
set(gcf, 'paperunit','inches', 'units','inches','PaperSize',[fw,fh],'pos',[2,2,fw,fh]);
h1 = plot(f1.myPs, 1-f1.ratioOut, 'o-','markersize',8);
hold on
h2 = plot(f2.myPs, 1-f2.ratioOut, 'x-','markersize',8);
h3 = plot(f2.myPs, 1-ratioAtInfBlockParam, 's--','markersize',8,'color',[0,0.6,0]); 

hold off, grid on
xlabel('QAOA depth $p$','interpreter','latex','fontsize',20)
ylabel('$1-R$','interpreter','latex','fontsize',22);
set(gca,'ylim',[0,0.65]);

lgd = legend([h1; h3; h2], 'Fully blockaded (optimized)', ...
    ['Finite NNN interaction using', 10, 'parameters optimized for blockade'], ...
    'Finite NNN interaction (optimized)');
set(lgd, 'interpreter','latex','pos',[0.435,0.48,0.46,0.2])


%% saving figure as PDF

saveas(gcf,'Fig_S7_QAOA_blockade_violation.pdf')
