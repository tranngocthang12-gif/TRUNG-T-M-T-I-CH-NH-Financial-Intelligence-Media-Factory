#!/bin/bash
# Replicates .github/workflows/tests.yml steps (except ledger_audit --github network step handled separately)
set -u
PY="$1"; cd "$2"
UNITTEST=$(grep 'UNITTEST:' .github/workflows/tests.yml | sed 's/.*UNITTEST: "//; s/"$//')
SCRIPTS=$(grep 'SCRIPTS:' .github/workflows/tests.yml | sed 's/.*SCRIPTS: "//; s/"$//')
echo "== coverage of tests list"
for f in tests/test_*.py; do n=$(basename "$f" .py); echo " $UNITTEST $SCRIPTS " | grep -q " $n " || { echo "MISSING $f"; }; done
echo "== PIT-001 replay"
$PY tools/pit001_audit.py > /tmp/pit_a_$$.json; $PY tools/pit001_audit.py > /tmp/pit_b_$$.json; cmp /tmp/pit_a_$$.json /tmp/pit_b_$$.json && echo PIT_DETERMINISTIC
$PY -c "import json; x=json.load(open('/tmp/pit_a_$$.json')); print('PIT-001:',x['conclusion'],'findings=',len(x['findings']))"
echo "== pytest unittest"
$PY -m pytest -q -p no:cacheprovider $(for n in $UNITTEST; do printf "tests/%s.py " "$n"; done) 2>&1 | tail -4
echo "== scripts"
for n in $SCRIPTS; do echo "--- $n"; $PY -m "tests.$n" > /tmp/s_$$.log 2>&1 && echo "OK $n" || { echo "FAIL $n"; tail -20 /tmp/s_$$.log; }; done
echo "== order"
$PY -m pytest -q -p no:cacheprovider tests/test_adjustment.py tests/test_governance.py 2>&1 | tail -1
$PY -m pytest -q -p no:cacheprovider tests/test_governance.py tests/test_adjustment.py 2>&1 | tail -1
echo "== b1"; $PY tools/b1_price_evidence.py > /tmp/b1_$$.log 2>&1 && echo B1_OK || { echo B1_FAIL; tail -5 /tmp/b1_$$.log; }
echo "== validate"; $PY tools/validate.py 2>&1 | tail -5
echo "== git status"; git status --porcelain | head
