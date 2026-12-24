"""杯赛资格赛及小组赛规则。纯计算，设置页和比赛使用同一套规则。"""


def cup_prelim(size):
    """一场资格赛淘汰一队，直至最接近且不超过参赛数的 2 的幂。"""
    return size - (1 << (size.bit_length()-1))


def group_prelim(qualified):
    return cup_prelim(qualified)


def group_counts(size):
    return tuple(range(1, size//3+1))


def qualified_counts(size):
    return tuple(n for n in (2, 3, 4, 6, 8, 12, 16, 24, 32) if n <= size)


def stage_counts(size):
    """先踢总榜再淘汰的赛制至少淘汰一队。"""
    return qualified_counts(size-1)


def stage_default(size, swiss=False):
    """联赛沿用相同规模小组赛的默认晋级总数。瑞士轮优先三分之二。"""
    choices = stage_counts(size)
    if not swiss:
        return min(defaults(size)[1], choices[-1])
    return min(choices, key=lambda n: (abs(3*n-2*size), -n))


def default_qualified(size, groups):
    if not groups:
        return 2
    return next(n for n in qualified_counts(size) if n >= 2*groups)


def group_sizes(size, groups):
    if not groups:
        return []
    base, extra = divmod(size, groups)
    return [base + (i < extra) for i in range(groups)]


def defaults(size):
    if size == 2:
        return 0, 2
    groups = {6: 2, 12: 4}.get(size, max(1, (size+2)//4))
    return groups, default_qualified(size, groups)
