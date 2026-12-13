"""El gasto de IA del mes, de todo el sistema (C09 §6)."""

from typing import Protocol


class RegistroDeGasto(Protocol):
    async def sumar(self, mes: str, micro: int) -> int:
        """El total del mes, en millonésimas de dólar, ya con esto."""
        ...

    async def total(self, mes: str) -> int: ...

    async def estrenar_aviso(self, mes: str, porcentaje: int) -> bool:
        """Verdadero solo la primera vez que se avisa ese porcentaje (o uno mayor) en el mes."""
        ...
