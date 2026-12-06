"""Logical body ownership derived from existing ordered feature dependencies."""

def body_owners(features):
    owners = {}
    for feature in features:
        kind,p = feature.type,feature.parameters
        if kind == 'box' or kind in ('split_part','extrude_part') or kind in ('extrude','revolve') and p.operation == 'new':
            owners[feature.id] = feature.id
        elif kind in ('extrude','revolve','boolean','chamfer','fillet','shell','split','transform'):
            owners[feature.id] = owners.get(p.target_id,p.target_id)
    return owners
