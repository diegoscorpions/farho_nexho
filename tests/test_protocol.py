"""Tests for the documented Farho protocol without a Home Assistant installation."""

import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

# Load the protocol as part of its package without importing Home Assistant.
package = types.ModuleType("_farho_test_package")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "farho_local")]
sys.modules[package.__name__] = package
protocol = importlib.import_module("_farho_test_package.protocol")


class TemperatureTests(unittest.TestCase):
    def test_examples_and_boundaries(self):
        for value, expected in ((20, 20.0), (149, 21.5), (151, 23.5)):
            self.assertEqual(protocol.decode_temperature(value), expected)
        for value, expected in ((5.0, 5), (21.5, 149), (35.0, 35)):
            self.assertEqual(protocol.encode_temperature(value), expected)

    def test_reject_invalid_values(self):
        for value in (4.5, 35.5, 21.25, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(protocol.FarhoProtocolError):
                protocol.encode_temperature(value)
        for value in (-1, 256):
            with self.subTest(value=value), self.assertRaises(protocol.FarhoProtocolError):
                protocol.decode_temperature(value)

    def test_parse_status(self):
        status = protocol.parse_status("ok,23,9,149")
        self.assertEqual(
            (status.current_temperature, status.raw_status, status.target_temperature),
            (23.0, 9, 21.5),
        )
        for response in ("ok,23,9", "ok,23,9,149,1", "ok,x,9,149", "ok,256,9,149", "ok,23,256,149", "error"):
            with self.subTest(response=response), self.assertRaises(protocol.FarhoProtocolError):
                protocol.parse_status(response)

    def test_reject_command_injection_in_device_id(self):
        for value in ("1#1#0", "1#1#0#0*T30/", "1#1#0#-1", ""):
            with self.subTest(value=value), self.assertRaises(protocol.FarhoProtocolError):
                protocol.validate_device_id(value)


class FakeDevice(asyncio.DatagramProtocol):
    def __init__(self):
        self.messages = []
        self.response = b"ok,23,9,149\x00"
        self.drop_replies = 0

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.messages.append(data)
        if self.drop_replies:
            self.drop_replies -= 1
            return
        if self.response is not None:
            self.transport.sendto(self.response, addr)


class DatagramTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        loop = asyncio.get_running_loop()
        self.transport, self.device = await loop.create_datagram_endpoint(
            FakeDevice, local_addr=("127.0.0.1", 0)
        )
        self.port = self.transport.get_extra_info("sockname")[1]

    async def asyncTearDown(self):
        self.transport.close()

    async def test_real_udp_read_and_write(self):
        status = await protocol.get_status("127.0.0.1", self.port, "1#1#0#0")
        self.assertEqual(status.target_temperature, 21.5)
        self.device.response = b"OK\x00"
        result = await protocol.send_command("127.0.0.1", self.port, "D#1#1#0#0*T149/")
        self.assertEqual(result, "OK")
        self.assertEqual(self.device.messages, [b"D#1#1#0#0*?T/", b"D#1#1#0#0*T149/"])

    async def test_timeout_and_non_ascii_response(self):
        self.device.response = None
        with self.assertRaises(TimeoutError):
            await protocol.send_command("127.0.0.1", self.port, "query", timeout=0.02)
        self.device.response = b"\xff"
        with self.assertRaises(protocol.FarhoProtocolError):
            await protocol.send_command("127.0.0.1", self.port, "query")

    async def test_real_udp_recovers_from_lost_reply(self):
        self.device.drop_replies = 1
        send_command = protocol.send_command

        async def short_timeout(host, port, payload):
            return await send_command(host, port, payload, timeout=0.02)

        with patch.object(protocol, "send_command", side_effect=short_timeout), patch.object(
            protocol, "STATUS_RETRY_DELAY", 0
        ):
            status = await protocol.get_status("127.0.0.1", self.port, "1#1#0#0")
        self.assertEqual(status.target_temperature, 21.5)
        self.assertEqual(self.device.messages, [b"D#1#1#0#0*?T/"] * 2)


class StatusRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_recovers_after_two_lost_replies(self):
        sender = AsyncMock(side_effect=[TimeoutError(), TimeoutError(), "OK,22,5,150"])
        with patch.object(protocol, "send_command", sender), patch.object(
            protocol.asyncio, "sleep", new_callable=AsyncMock
        ):
            status = await protocol.get_status("127.0.0.1", 6653, "1#1#0#0")
        self.assertEqual(status.target_temperature, 22.5)
        self.assertEqual(sender.await_count, 3)
        for call in sender.call_args_list:
            self.assertEqual(call.args, ("127.0.0.1", 6653, "D#1#1#0#0*?T/"))

    async def test_reports_failure_after_all_attempts(self):
        sender = AsyncMock(side_effect=TimeoutError("Sin respuesta"))
        with patch.object(protocol, "send_command", sender), patch.object(
            protocol.asyncio, "sleep", new_callable=AsyncMock
        ):
            with self.assertRaisesRegex(TimeoutError, "3 intentos"):
                await protocol.get_status("127.0.0.1", 6653, "1#1#0#0")
        self.assertEqual(sender.await_count, 3)

    async def test_does_not_retry_invalid_response(self):
        sender = AsyncMock(return_value="invalid")
        with patch.object(protocol, "send_command", sender):
            with self.assertRaises(protocol.FarhoProtocolError):
                await protocol.get_status("127.0.0.1", 6653, "1#1#0#0")
        self.assertEqual(sender.await_count, 1)

    async def test_cancellation_is_not_retried(self):
        sender = AsyncMock(side_effect=asyncio.CancelledError())
        with patch.object(protocol, "send_command", sender):
            with self.assertRaises(asyncio.CancelledError):
                await protocol.get_status("127.0.0.1", 6653, "1#1#0#0")
        self.assertEqual(sender.await_count, 1)


if __name__ == "__main__":
    unittest.main()
