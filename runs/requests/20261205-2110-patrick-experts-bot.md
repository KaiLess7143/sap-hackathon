author:   patrick
commit:   94139961ca410cd72480b4f848ec1ebb63c4e72a
runtime:  t4
timeout:  30m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_experts -v
collect: []
why: train-strategy-experts 2.4 normalisation and 2.5 V6ExpertBot, first run
