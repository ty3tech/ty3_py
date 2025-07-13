def clamp(n, min, max):
    if n < min:
        return min
    elif n > max:
        return max
    else:
        return n
    
def min(*n):
    m = None
    for i in range(len(n)):
        if m is None or n[i] < m:
            m = n[i]
            
    return m

def max(*n):
    m = None
    for i in range(len(n)):
        if m is None or n[i] > m:
            m = n[i]
            
    return m

def seq(i, min, max):
    if i > max:
        return min
    else:
        return i
    
def avg(*n) -> float:
    return sum(n) / len(n)