"""Installation preference is independent of network compatibility."""
from version_policy import state
def decision(policy,version,now,auto_update=True,active_transfers=0,verified_package=False):
    if type(auto_update) is not bool or type(active_transfers) is not int or active_transfers<0 or type(verified_package) is not bool:raise ValueError('update settings')
    compatibility=state(policy,version,now)
    if compatibility in ('current','pending'):action='none'
    elif not auto_update:action='manual'
    elif active_transfers:action='wait-for-transfers'
    elif not verified_package:action='prepare-package'
    else:action='ready-to-install'
    return dict(compatibility=compatibility,action=action,deadline=policy['deadline'],drain_until=policy['drain_until'])
