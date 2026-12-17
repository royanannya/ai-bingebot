import os

# Keep the offline tests on the hand-made catalogue even after a TMDB sync.
os.environ["BINGEBOT_CATALOGUE"] = "builtin"
