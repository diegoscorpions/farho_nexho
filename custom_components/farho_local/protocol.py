"""Communication and message validation for the Farho UDP protocol."""

import asyncio
from dataclasses import dataclass
import math
import logging
import re

from .const import (
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    STATUS_ATTEMPTS,
    STATUS_RETRY_DELAY,
    UDP_TIMEOUT,
)

DEVICE_ID_PATTERN = re.compile(r"[0-9]+#[0-9]+#[0-9]+#[0-9]+")
_LOGGER = logging.getLogger(__name__)


class FarhoProtocolError(ValueError):
    """The device sent an invalid response or a command was invalid."""


@dataclass(frozen=True)
class FarhoStatus:
    """The values reported by a radiator."""

    current_temperature: float
    target_temperature: float
    raw_status: int
    raw_response: str


def validate_device_id(device_id: str) -> str:
    """Validate an address before inserting it into a command."""
    if not DEVICE_ID_PATTERN.fullmatch(device_id):
        raise FarhoProtocolError("El identificador debe tener cuatro números separados por #")
    return device_id


def decode_temperature(value: int) -> float:
    """Decode the half-degree flag in an unsigned byte."""
    if not 0 <= value <= 255:
        raise FarhoProtocolError("La temperatura recibida no es un byte")
    return float(value & 0x7F) + (0.5 if value & 0x80 else 0.0)


def encode_temperature(temperature: float) -> int:
    """Encode an allowed setpoint without rounding silently."""
    if (
        not math.isfinite(temperature)
        or not MIN_TEMPERATURE <= temperature <= MAX_TEMPERATURE
        or temperature * 2 != int(temperature * 2)
    ):
        raise FarhoProtocolError(
            f"La consigna debe estar entre {MIN_TEMPERATURE} y "
            f"{MAX_TEMPERATURE} °C, en pasos de 0,5 °C"
        )
    whole = int(temperature)
    return whole + (128 if temperature != whole else 0)


def parse_status(response: str) -> FarhoStatus:
    """Parse a complete status response, rejecting invalid fields."""
    parts = response.split(",")
    if len(parts) != 4 or parts[0].strip().lower() != "ok":
        raise FarhoProtocolError(f"Respuesta de estado inesperada: {response!r}")
    try:
        current, status, target = (int(value.strip()) for value in parts[1:])
    except ValueError as err:
        raise FarhoProtocolError(f"Valores de estado inválidos: {response!r}") from err
    if not 0 <= status <= 255:
        raise FarhoProtocolError(f"Estado fuera de rango: {status}")
    return FarhoStatus(
        current_temperature=decode_temperature(current),
        target_temperature=decode_temperature(target),
        raw_status=status,
        raw_response=response,
    )


class _DatagramProtocol(asyncio.DatagramProtocol):
    def __init__(self, response: asyncio.Future[bytes]) -> None:
        self.response = response

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if not self.response.done():
            self.response.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self.response.done():
            self.response.set_exception(exc)


async def send_command(
    host: str, port: int, payload: str, timeout: float = UDP_TIMEOUT
) -> str:
    """Send one command using a connected UDP socket and await its reply."""
    loop = asyncio.get_running_loop()
    response: asyncio.Future[bytes] = loop.create_future()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: _DatagramProtocol(response), remote_addr=(host, port)
    )
    try:
        transport.sendto(payload.encode("ascii"))
        try:
            data = await asyncio.wait_for(response, timeout)
        except TimeoutError as err:
            raise TimeoutError(
                f"Sin respuesta UDP de {host}:{port} en {timeout:g} segundos"
            ) from err
    finally:
        transport.close()
    try:
        return data.decode("ascii").strip("\x00\r\n ")
    except UnicodeDecodeError as err:
        raise FarhoProtocolError("La respuesta UDP no es ASCII") from err


async def get_status(host: str, port: int, device_id: str) -> FarhoStatus:
    """Retry lost read replies, but never return stale data as a successful read."""
    validate_device_id(device_id)
    query = f"D#{device_id}*?T/"
    for attempt in range(1, STATUS_ATTEMPTS):
        try:
            return parse_status(await send_command(host, port, query))
        except TimeoutError:
            _LOGGER.debug(
                "Sin respuesta de %s:%s, canal %s, intento %s/%s; reintentando",
                host, port, device_id, attempt, STATUS_ATTEMPTS,
            )
            await asyncio.sleep(STATUS_RETRY_DELAY)
    try:
        return parse_status(await send_command(host, port, query))
    except TimeoutError as err:
        raise TimeoutError(
            f"Sin respuesta UDP de {host}:{port}, canal {device_id}, "
            f"tras {STATUS_ATTEMPTS} intentos de {UDP_TIMEOUT:g} segundos"
        ) from err
