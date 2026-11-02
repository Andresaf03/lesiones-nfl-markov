"""Matemática genérica del curso, independiente de la aplicación.

markov     estimación y análisis de cadenas en tiempo discreto
bayes      actualizaciones conjugadas (Dirichlet-multinomial, Gamma-Poisson)
poisson    conteos, sobredispersión y tiempos sin memoria
regresion  regresión de Poisson con fragilidad Gamma por unidad (v2)
"""

import numpy as np
import numpy.typing as npt

Matriz = npt.NDArray[np.float64]
Vector = npt.NDArray[np.float64]
