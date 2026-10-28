"""Etapa `figuras`: todo lo que consumen documento/ y presentacion/.

Figuras (PDF en resultados/figuras/):
    matrices_posicion.pdf      heatmap de P̂ por grupo de posición
    semanas_esperadas.pdf      D_i contra semanas restantes, por estado inicial
    credibilidad.pdf           p̂ del grupo contra media posterior (encogimiento)
    fragilidad.pdf             λ_j crudo contra posterior
    prima_posterior.pdf        distribución de la prima para jugadores de ejemplo
Tablas (.tex con booktabs en resultados/tablas/):
    hipotesis.tex, primas.tex, validacion.tex, matriz_liga.tex

El diagrama de estados no sale de aquí: es TikZ en documento/tikz/.
"""

from __future__ import annotations

from estocastico.config import Config


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F4: figuras y tablas")
