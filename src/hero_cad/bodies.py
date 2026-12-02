"""Logical body ownership derived from existing ordered feature dependencies."""

def body_owners(features):
    owners = {}
    for feature in features:
        kind,p = feature.type,feature.parameters
        if kind == 'box' or kind == 'split_part' or kind in ('extrude','revolve') and p.operation == 'new':
            owners[feature.id] = feature.id
        elif kind in ('extrude','revolve','boolean','chamfer','shell','split'):
            owners[feature.id] = owners.get(p.target_id,p.target_id)
    return owners
