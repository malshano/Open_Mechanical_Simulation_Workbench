"""np.unique over the rows of triangle lists, fast.

Meshes are searched for shared faces over and over (the outside of the mesh, the OpenFOAM mesh, which boundary triangle is which cell face). The
usual way, np.unique(rows, axis=0), sorts rows of three numbers as bytes and takes seconds on a million cells, with the window frozen while it
runs. A triangle's sorted corners fit in one 63-bit integer when the node numbers are below 2**21 (two million); sorting one integer is about ten
times faster, and the result is the same: the integers sort in the same order as the rows."""
from __future__ import annotations

import numpy as np

LIMIT = 1 << 21


def pack(rows: np.ndarray):
    """One integer for each row of three corner numbers (the row must already be sorted if the order of the corners is to count for nothing), or
    None when the rows are not three non-negative numbers below 2**21."""
    a = np.asarray(rows)
    if a.ndim != 2 or a.shape[1] != 3 or not len(a) or int(a.max()) >= LIMIT or int(a.min()) < 0:
        return None
    a = a.astype(np.int64)
    return (a[:, 0] << 42) | (a[:, 1] << 21) | a[:, 2]


def unique_rows(rows: np.ndarray, return_inverse: bool = False, return_counts: bool = False):
    """np.unique(rows, axis=0, ...) for rows of three small whole numbers, the same result (the inverse and the counts are flat). Other rows take the
    general way."""
    k = pack(rows)
    if k is None:
        out = np.unique(rows, axis=0, return_inverse=return_inverse, return_counts=return_counts)
        if not return_inverse:
            return out
        out = list(out) if isinstance(out, tuple) else [out]
        out[1] = np.asarray(out[1]).ravel()
        return tuple(out)
    res = np.unique(k, return_inverse=return_inverse, return_counts=return_counts)
    if not isinstance(res, tuple):
        res = (res,)
    u = res[0]
    rows_u = np.stack([u >> 42, (u >> 21) & (LIMIT - 1), u & (LIMIT - 1)], axis=1).astype(np.asarray(rows).dtype)
    out = (rows_u, *(np.asarray(r).ravel() for r in res[1:]))
    return out if len(out) > 1 else out[0]
