import struct
from betclic_api import BetclicClient
from betclic_api.client import MARKET_CODES
from betclic_api.proto import (
    encode_varint, decode_varint, encode_field_varint,
    encode_field_string, decode_protobuf, grpc_frame,
    decode_fixed64_as_double,
)

# Synthetic fixtures only. No client instance or network requests.
assert callable(BetclicClient)
assert MARKET_CODES["props"] == "ca_ftb_prp"  # football only
print("PASS: imports and football market category (NBA not validated)")
for n in (0, 1, 127, 128, 16384, 2**40):
    encoded = encode_varint(n)
    assert decode_varint(encoded, 0) == (n, len(encoded))
print("PASS: varint round trips")
payload = encode_field_varint(1, 123) + encode_field_string(2, "Fixture")
assert decode_protobuf(payload) == {1: [123], 2: [b"Fixture"]}
assert grpc_frame(payload) == b"\x00" + struct.pack(">I", len(payload)) + payload
assert decode_fixed64_as_double(struct.pack("<d", 1.85)) == 1.85
print("PASS: synthetic protobuf, framing and double")
print("OFFLINE ONLY: no live data, coverage or access rights validated")
