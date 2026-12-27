"""Verify legacy tables before a migration treats them as already applied."""

from sqlalchemy import inspect


def table_exists_compatible(bind, model_table) -> bool:
    inspector = inspect(bind)
    name = model_table.name
    if not inspector.has_table(name):
        return False

    actual_columns = {column["name"]: column for column in inspector.get_columns(name)}
    missing = set(model_table.columns.keys()) - set(actual_columns)
    if missing:
        raise RuntimeError(f"Existing {name} table is missing columns: {sorted(missing)}. Inspect it before migration.")

    actual_pk = set(inspector.get_pk_constraint(name).get("constrained_columns") or [])
    expected_pk = {column.name for column in model_table.primary_key.columns}
    if actual_pk != expected_pk:
        raise RuntimeError(f"Existing {name} table has an unexpected primary key. Inspect it before migration.")

    actual_fks = {(tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]))
                  for fk in inspector.get_foreign_keys(name)}
    expected_fks = {((column.name,), foreign.column.table.name, (foreign.column.name,))
                    for column in model_table.columns for foreign in column.foreign_keys}
    if not expected_fks.issubset(actual_fks):
        raise RuntimeError(f"Existing {name} table has missing foreign keys. Inspect it before migration.")

    for column in model_table.columns:
        actual = actual_columns[column.name]
        if column.nullable is False and actual["nullable"]:
            raise RuntimeError(f"Existing {name}.{column.name} is nullable but the model requires NOT NULL.")
        if not isinstance(actual["type"], column.type._type_affinity):
            raise RuntimeError(f"Existing {name}.{column.name} has an unexpected SQL type. Inspect it before migration.")
    return True
