def nano(ns:float) -> float:
    """
    Returns the given nanoseconds in seconds
    
    :param float ns: The nanoseconds to convert

    :returns float: The nanoseconds in whole seconds
    """
    return ns / 1000000000

def micro(us:float) -> float:
    return us / 1000000

def milli(ms:float) -> float:
    return ms / 1000