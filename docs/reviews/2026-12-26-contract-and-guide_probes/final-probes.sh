set -eu
export HOME="$PWD/scratch/home" TMPDIR="$PWD/scratch/tmp" PYTHONDONTWRITEBYTECODE=1; mkdir -p "$HOME" "$TMPDIR"
set -x
python3 scratch/tree.py altcd | sed '1s|GIT_INDEX_FILE=.*/|GIT_INDEX_FILE=.../|'
python3 scratch/tree.py altcase | sed '1s|GIT_INDEX_FILE=.*/|GIT_INDEX_FILE=.../|'
python3 scratch/tree.py deepindex
python3 scratch/tree.py config
python3 scratch/tree.py upper
python3 scratch/tree.py otherroot | cut -c1-64
python3 scratch/tree.py suffix
python3 scratch/finance.py oldmerge
python3 scratch/finance.py oldback | grep PASS
python3 scratch/finance.py unresolved | grep -E 'before|after'
python3 scratch/finance.py split
python3 scratch/finance.py spill
python3 scratch/finance.py spillfixed | tail -1
python3 scratch/finance.py shared
python3 scratch/finance.py tie
python3 scratch/finance.py timefirst
python3 scratch/finance.py type
python3 scratch/finance.py dangling
python3 scratch/finance.py onlyattempt
python3 scratch/finance.py plain | tail -1
python3 scratch/finance.py noacct | tail -2
python3 scratch/finance.py bignumber
python3 scratch/finance.py agg | tail -2
python3 scratch/finance.py nulls
python3 scratch/finance.py precise
python3 scratch/finance.py prefix2
python3 scratch/finance.py reglinkshort
python3 scratch/docs.py lint | sed -n '1p;5p'
python3 scratch/docs.py envsmall
python3 scratch/docs.py citation | head -4
