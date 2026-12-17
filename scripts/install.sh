#!/usr/bin/env sh
# Installs the simulator and everything the race runner needs, at tested versions.
# Run it inside a Python 3.9 or 3.10 virtual environment (or in the Docker image).
set -e
cd "$(dirname "$0")/.."
python -c 'import sys; v = sys.version_info[:2]; assert v in ((3, 9), (3, 10)), "Use Python 3.9 or 3.10, this is %d.%d" % v'
python -m pip install --quiet "pip==23.3.2" "setuptools==65.5.0" "wheel==0.38.4"
python -m pip install --quiet --no-build-isolation -r requirements.txt
python -c "import f110_gym, numba, imageio_ffmpeg; print('Simulator installed. Try: python race.py timetrial gap_follow --map berlin --laps 3')"
