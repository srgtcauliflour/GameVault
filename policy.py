"""Participation policy primitives; local evidence is not remote proof."""
MIN_STORAGE=50_000_000_000
MIN_POPULATED=1_000_000_000
STANDARD_REPLICAS=10
AT_RISK_REPLICAS=15
CRITICAL_REPLICAS=20
RESERVE_PERCENT=20

def contribution(sizes,held,quota):
    """Only unique manifest-referenced, verified bytes count.
    Caller must verify held bytes against their hashes before calling.
    """
    if type(quota) is not int or quota<0:raise ValueError('quota')
    if any(type(s) is not int or s<=0 for s in sizes.values()):raise ValueError('sizes')
    total=sum(sizes.values())
    required=min(total,MIN_POPULATED)
    populated=sum(s for h,s in sizes.items() if held.get(h)==s)
    return dict(allocated=quota,required=required,populated=populated,
                catalogue_bytes=total,eligible=quota>=MIN_STORAGE and populated>=required,
                bootstrap_exception=total<MIN_POPULATED)

def local_contribution(v):
    from repair import manifest_sizes
    from placement import inventory
    return contribution(manifest_sizes(v),inventory(v)['held'],v.quota)

def population_candidates(sizes,held,available):
    """Stable ordering of missing real segments, including fully replicated ones."""
    return sorted(h for h,s in sizes.items() if held.get(h)!=s and available.get(h)==s)

def replica_target(risk):
    return {'healthy':STANDARD_REPLICAS,'at-risk':AT_RISK_REPLICAS,'critical':CRITICAL_REPLICAS}[risk]
