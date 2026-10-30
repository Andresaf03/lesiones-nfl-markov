"""Pruebas de lesiones.absorcion con una cadena hecha a mano y fórmulas cerradas.

Desde S: se queda con 1 − q − r, va a R con r y sale (X) con q. Desde R: vuelve a S
con b y se queda con 1 − b. Desde L y F: vuelve a S con certeza.
"""

import numpy as np
import pytest

from estocastico.config import CONFIG
from estocastico.lesiones import absorcion

S, L, F, R, X = (CONFIG.estados.indice(e) for e in ("S", "L", "F", "R", "X"))
Q_SALIDA, R_RESERVA, B_REGRESO, HORIZONTE = 0.02, 0.05, 0.25, 17


def _cadena() -> np.ndarray:
    P = np.zeros((5, 5))
    P[S, [S, R, X]] = [1 - Q_SALIDA - R_RESERVA, R_RESERVA, Q_SALIDA]
    P[R, [S, R]] = [B_REGRESO, 1 - B_REGRESO]
    P[L, S] = P[F, S] = 1.0
    P[X, X] = 1.0
    return P


def test_medidas_coinciden_con_formulas_cerradas() -> None:
    medidas = absorcion.medidas(_cadena(), HORIZONTE, CONFIG)
    q, r, b, h = Q_SALIDA, R_RESERVA, B_REGRESO, HORIZONTE
    assert medidas["regreso_L"] == pytest.approx(1.0)
    assert medidas["regreso_F"] == pytest.approx(1.0)
    assert medidas["regreso_R"] == pytest.approx(1 / b)
    # t_S = 1 + (1 − q − r) t_S + r t_R y t_R = 1/b + t_S  ⇒  t_S = (1 + r/b) / q
    assert medidas["vida_roster"] == pytest.approx((1 + r / b) / q)
    assert medidas["vuelve_desde_R"] == pytest.approx(1 - (1 - b) ** h)
    assert medidas["reserva_temporada"] == pytest.approx(r * (1 - (1 - q - r) ** h) / (q + r))
