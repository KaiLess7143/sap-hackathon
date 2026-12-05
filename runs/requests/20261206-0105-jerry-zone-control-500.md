author:   jerry
commit:   09f8fa64b9b07ea7a5c2250869cc9ec9cfc70b6b
runtime:  t4
timeout:  45m
priority: normal
commands:
  - python -m bot.training.zone_control_search --ticks 500 --workers 2 --screen-games 100 --search-games 50 --validation-games 400 --output openspec/changes/catalog-strategies/real-field/rivals/networth_search/round1.json
collect:
  - openspec/changes/catalog-strategies/real-field/rivals/networth_search/
why: paired 500-tick comparison of four log-derived zone-overlap strategies against the updated winner baseline, selecting on median final net worth and reporting mean, market share, qualification and auction spend
