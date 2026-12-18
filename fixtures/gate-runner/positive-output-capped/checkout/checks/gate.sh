#!/usr/bin/env bash
# I11: 200 KB on stdout against a 4096-byte cap, then the result line, which must survive.
for i in $(seq 1 2000); do printf 'filler line %05d %s\n' "$i" "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"; done
echo "PASS fixture: the result line after 200 KB of output"
