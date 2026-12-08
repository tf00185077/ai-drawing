import hashlib
import json
import struct

import pytest

from app.services.lora_delivery import DeliveryError, validate_final


@pytest.mark.parametrize(
    ("alpha_name", "paired"),
    [
        pytest.param("lora_unet_attn.alpha", True, id="paired-alpha"),
        pytest.param("lora_unet_other.alpha", False, id="orphan-alpha"),
    ],
)
def test_validate_final_requires_a_matching_weight_pair_for_scalar_alpha(tmp_path, alpha_name, paired):
    header = {
        "lora_unet_attn.lora_down.weight": {"dtype": "F16", "shape": [2, 3], "data_offsets": [0, 12]},
        "lora_unet_attn.lora_up.weight": {"dtype": "F16", "shape": [4, 2], "data_offsets": [12, 28]},
        alpha_name: {"dtype": "F32", "shape": [], "data_offsets": [28, 32]},
    }
    encoded = json.dumps(header).encode()
    encoded += b" " * (-len(encoded) % 8)
    content = struct.pack("<Q", len(encoded)) + encoded + bytes(28) + struct.pack("<f", 2.0)
    path = tmp_path / "trained.safetensors"
    path.write_bytes(content)

    if paired:
        assert validate_final(path, tmp_path) == hashlib.sha256(content).hexdigest()
    else:
        with pytest.raises(DeliveryError) as error:
            validate_final(path, tmp_path)
        assert error.value.code == "invalid_lora_output"
