"""Velas sin splits pendientes: compartido por la descarga (fetch_equities) y la validación (fase 21)."""


FACTORES_SPLIT = (2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50)


def desplit(df):
    """Yahoo a veces no ajusta un split (sobre todo los contrasplits): un salto diario que coincide con un factor
    de split típico (2:1, 1:10…) se ajusta hacia atrás, como hace la web (splitSafe en carteras.js)."""
    df = df.copy()
    c = df["Close"]
    for i in range(1, len(c)):
        a, b = c.iloc[i - 1], c.iloc[i]
        if not (a and b) or a != a or b != b:
            continue
        q = b / a
        if 0.6 < q < 1.6:
            continue
        for k in FACTORES_SPLIT:
            f = k if abs(q / k - 1) < 0.04 else 1 / k if abs(q * k - 1) < 0.04 else None
            if f:
                for col in ("Open", "High", "Low", "Close"):
                    if col in df:
                        df.iloc[:i, df.columns.get_loc(col)] *= f
                if "Volume" in df:
                    df.iloc[:i, df.columns.get_loc("Volume")] /= f
                c = df["Close"]
                break
    return df
