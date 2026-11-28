

To reproduce the learning curves and average reward figures:  
`python src\train_agents.py`  
`python src\visualize_results.py`  
Results under `data\plots`  

To reproduce the Q-Table gif:  
`python src\visualize_q_values.py --algorithm qlearning --episodes 100000 --output data\qlearning_q_values.gif --fps 20 --snapshot-interval 100 --dpi 70`
