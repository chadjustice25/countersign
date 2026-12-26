set -eu
for probe in child external partial ordinary nested staged deep mask collision local; do
 echo "python3 scratch/a.py $probe"
 python3 scratch/a.py "$probe"
done
for probe in early other late extra extra-crash actor override single reset offset same-second misroute missing kill; do
 echo "python3 scratch/b.py $probe"
 python3 scratch/b.py "$probe"
done
for probe in lint gate research commands; do
 echo "python3 scratch/c.py $probe"
 python3 scratch/c.py "$probe"
done
python3 scratch/count.py
