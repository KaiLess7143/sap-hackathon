author:   jerry
commit:   main
runtime:  t4
runner:   colab
timeout:  30m
priority: normal
commands:
  - python -m bot.training.simulator.cuda_real_field --games 32 --ticks 500 --map-index 0 --cpu-workers 2 --json runs/results/cuda-real-field/map0.json
  - python -m bot.training.simulator.cuda_real_field --games 32 --ticks 500 --map-index 1 --cpu-workers 2 --json runs/results/cuda-real-field/map1.json
collect:
  - runs/results/cuda-real-field/
why: Compare CUDA with a same-seed CPU multiprocessing baseline on both practice maps using the calibrated auction field.
