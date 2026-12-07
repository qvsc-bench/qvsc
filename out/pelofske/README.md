# Dataset for the manuscript titled "Benchmarking Two Analog Quantum Computer Modalities with Quantum Annealing of Maximum Independent Set Problems"


- Aquila_JSON_results.tar.gz: Raw JSON measurements from the Aquila device. 
Each filename is named as "MIS_unit_disk_sampling_{anneal_time}_prob1_{dropout}_rep{rep_index}.json". 
rep index is in range from 1 to 10, which denotes a sample repetition. Dropout denotes the site-wise dropout rate of the instance. 
And anneal_time is the total annealing time used. 
Each JSON file contains 1000 samples. 
These raw results did not contain any QPU time to report. 


- DWave_results.tar.gz: Raw compressed D-Wave results. 
Each file is as "{QA_device}_{unique_graph_id}_{chain_strength_value}_{AT}_{dropout}_1_{rep_index}_{ANNEALS}".
QA_device is the chip id of the device, unique_graph_id is a string that corresponds to the graph of the device. 
chain_strength_value is the relative chain strength used. 
AT is short for annealing time, in microseconds. 
dropout is the site-dropout density rate (this corresponds to a particular instance. 
Each of these compressed files is a single D-Wave job. rep_index and ANNEALS report how many ANNEALS are used in that job, and a unique count of how many jobs have been run with these parameters. 


In this directory is also the raw QPU time used for each job. 

Each of the groups of D-Wave results are a JSON file that has been compressed. Using python, these can be decompressed like this:
"""
import zlip
import json
with open(path+".json.zip", mode="rb") as fin:
		data = fin.read()
		decompressed = zlib.decompress(data)
		data = json.loads(decompressed)
"""

- graph_instances.tar.gz: the graphs of the nine instances used in this study. The last floating point number in the file names denote the dropout probability (1-density as used in the manuscript). 


- DWave_hardware_graphs.tar.gz contains the exact D-Wave hardware graphs, with the unique graph name in the filename. 


- DWave_embeddings.tar.gz: contains all of the minor-embeddings for each of the 9 instances onto each of the D-Wave hardware graphs. The keys in the dictionaries are the logical node index, and the values
are the list of physical qubits that form a chain. 


Email: epelofske@lanl.gov
LA-UR-26-30625
