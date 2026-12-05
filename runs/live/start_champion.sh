#!/usr/bin/env bash
# Wrapper: SERVER TEAM KEY TICKS [GAME] env vars, bot fixed to rule:champion. See start_bot.sh.
BOT=rule:champion exec "$(dirname "$0")/start_bot.sh"
