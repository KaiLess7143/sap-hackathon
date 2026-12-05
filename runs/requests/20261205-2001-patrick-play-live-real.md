author:   patrick
commit:   main
runtime:  t4
timeout:  30m
priority: critical
commands:
  - REPO=$PWD bash runs/live/real_server_check.sh
collect:
  - runs/live/real-check-champion/
  - runs/live/real-check-two_store/
  - runs/live/real-check-price_cutter/
why: play_live champion + two_store + price_cutter on the REAL upstream server (local profile), 8 ticks, 10 s auction rounds
