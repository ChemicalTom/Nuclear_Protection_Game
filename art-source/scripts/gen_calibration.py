"""Objet étalon : cube de 1 m, flèche verte vers l'avant (-Y), repère rouge à droite (+X), repère jaune en haut."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
import np_lib as n
n.begin()
n.box((1, 1, 1), (0, 0, .5), "PaintedMetal", .02)
n.cyl(.1, .4, (0, -.7, .5), "LampGreen", axis="Y")
n.box((.3, .1, .1), (.65, 0, .5), "RedPaint")
n.box((.1, .1, .3), (0, 0, 1.15), "Hazard", group="Haut")
n.finish("Calibration", pivots={"Haut": (0, 0, 1)})
