author:   patrick
commit:   main
runtime:  t4
timeout:  30m
priority: critical
commands:
  - python -m unittest -v bot.training.tests.test_datagen bot.training.tests.test_env_v6 bot.training.tests.test_game_records bot.training.tests.test_interface bot.training.tests.test_live bot.training.tests.test_live_v6 bot.training.tests.test_moe bot.training.tests.test_simulator bot.training.tests.test_strategies bot.training.tests.test_tournament bot.training.tests.test_training bot.training.tests.test_v6_expert_bot 
collect:
why: R1 baseline, every unit test on main
