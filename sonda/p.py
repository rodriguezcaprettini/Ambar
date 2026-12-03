import sys,collections;sys.path.insert(0,"sonda");import be,requests
S=requests.Session();S.headers.update(be.UA)
A,e=be.superintendencia(S)
print(len(A));print(e)
print(collections.Counter((a["g"],a["t"]) for a in A))
print(A[0],A[-1])
