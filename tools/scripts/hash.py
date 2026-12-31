import sys,mmh3
print(f"{mmh3.hash64(sys.argv[1].encode(),signed=False)[0]:016x}")
