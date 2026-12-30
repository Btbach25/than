"""Prints what Than can read on this Mac. Handy in CI and in bug reports. Contains no personal data."""

import time

from than import macos
from than.monitor.sampler import Sampler
from than.monitor.session import find_unexpected_shutdown

sampler = Sampler()
sampler.sample()
time.sleep(1)
print(sampler.sample())
print("heaviest apps:", len(sampler.top_processes()))
print("displays:", macos._displays())
print("abnormal shutdown:", find_unexpected_shutdown(0))
