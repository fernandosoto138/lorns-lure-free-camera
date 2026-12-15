"""Install or remove the free-camera mod for the Linux Steam build."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import tempfile

GAME = Path.home() / ".local/share/Steam/steamapps/common/Lorn's Lure"
ASSEMBLY = GAME / "LornsLureLinux_Data/Managed/Assembly-CSharp.dll"
ORIGINAL = "63b704e2b67cf200ec11dc97bd88b71f6ed0f98ecbdb89b8f786f435a13df726"
u32 = struct.Struct("<I")


class Method:
    def __init__(self):
        self.code = bytearray()
        self.labels = {}
        self.fixups = []

    def op(self, opcode, token=None):
        self.code.append(opcode)
        if token is not None:
            self.code.extend(u32.pack(token))

    def branch(self, opcode, target):
        self.op(opcode, 0)
        self.fixups.append((len(self.code) - 4, target))

    def label(self, name):
        self.labels[name] = len(self.code)

    def member(self, index):
        self.op(0x28, 0x0A000000 + index)

    def game(self, index):
        self.op(0x28, 0x06000000 + index)

    def player_transform(self):
        self.op(0x02)
        self.member(0x95)

    def marker(self):
        self.player_transform()
        self.op(0x72, 0x700203BE)  # Existing user string "teleportPlayer"
        self.member(0x346)  # Transform.Find

    def camera(self):
        self.op(0x02)
        self.game(0x1501)  # BaseFirstPersonController.cameraTransform

    def destination(self):
        # This child stores the free camera's world coordinates in localPosition.
        # Its stored value stays independent of the player's movement and rotation.
        self.marker()
        self.op(0x16)
        self.member(0x1B4)  # GetChild(0)

    def movement(self):
        self.op(0x02)
        self.game(0x14AD)

    def body(self):
        self.movement()
        self.game(0x1546)  # capsule collider
        self.member(0x8F5)  # attached rigidbody

    def key(self, keycode, down=False):
        self.op(0x20, keycode)
        self.member(0x7DF if down else 0x1AA)

    def first_person_only(self):
        self.op(0x02)
        self.op(0x75, 0x0200025C)  # isinst BaseFirstPersonController
        self.branch(0x39, "original")

    def finish(self, original):
        self.label("original")
        self.code.extend(original)
        for offset, target in self.fixups:
            struct.pack_into("<i", self.code, offset, self.labels[target] - offset - 4)
        return struct.pack("<HHII", 0x3003, 8, len(self.code), 0) + self.code


def late_update(original):
    m = Method()
    m.camera()
    m.member(0xA4)
    m.branch(0x39, "original")
    m.key(49, down=True)  # Unity KeyCode.Alpha1 (top row)
    m.branch(0x39, "check_active")
    m.marker()
    m.member(0xA4)  # Unity Object -> bool
    m.branch(0x3A, "leave")
    m.op(0x02)
    m.game(0x14E5)  # controller paused
    m.branch(0x3A, "original")
    m.body()
    m.member(0x2B4)  # already kinematic
    m.branch(0x3A, "original")
    m.op(0x72, 0x700203BE)
    m.op(0x73, 0x0A0000E4)  # new GameObject(name)
    m.member(0xB7)
    m.player_transform()
    m.member(0x130)  # SetParent
    m.marker()
    m.camera()
    m.member(0x96)
    m.member(0x99)  # save the camera's original local position
    m.op(0x73, 0x0A0000CA)  # new GameObject()
    m.member(0xB7)
    m.marker()
    m.member(0x130)
    m.destination()
    m.camera()
    m.member(0xB6)
    m.member(0x99)  # initial free-camera world position
    m.movement()
    m.op(0x17)
    m.op(0x16)
    m.game(0x156F)  # CharacterMovement.Pause(true, false)
    m.branch(0x38, "fly")
    m.label("leave")
    m.camera()
    m.marker()
    m.member(0x96)
    m.member(0x99)  # restore camera offset on the player rig
    # Translate the body by the difference between the free-camera destination
    # and the restored eye position. Both positions are in world coordinates.
    m.body()
    m.op(0x25)  # dup the rigidbody for its position setter
    m.member(0x95)  # Component.transform
    m.member(0xB6)  # body transform position
    m.destination()
    m.member(0x96)  # stored free-camera world position
    m.camera()
    m.member(0xB6)  # restored eye position
    m.member(0x97)  # destination - restored eye
    m.member(0x98)  # body position + displacement
    m.member(0x382)  # Rigidbody.position, before resuming physics
    m.marker()
    m.member(0xAE)
    m.member(0xAA)  # Destroy marker with its GameObject
    m.movement()
    m.op(0x16)
    m.op(0x16)
    m.game(0x156F)  # resume without restoring fall velocity
    m.branch(0x38, "original")
    m.label("check_active")
    m.marker()
    m.member(0xA4)
    m.branch(0x39, "original")
    m.label("fly")
    m.destination()
    m.destination()
    m.member(0x96)
    m.member(0x9F)  # displacement starts at zero
    for key, axis, subtract in [(119, 0xB8, False), (115, 0xB8, True),
                                (100, 0x2DD, False), (97, 0x2DD, True),
                                (32, None, False), (306, None, True)]:
        m.key(key)
        label = f"after_{key}"
        m.branch(0x39, label)
        if axis is None:
            m.member(0x112)  # world up
        else:
            m.camera()
            m.member(axis)
        m.member(0x97 if subtract else 0x98)
        m.label(label)
    m.key(304)  # Left Shift
    m.branch(0x39, "walk")
    m.op(0x22)
    m.code.extend(struct.pack("<f", 40))
    m.branch(0x38, "scale")
    m.label("walk")
    m.op(0x22)
    m.code.extend(struct.pack("<f", 12))
    m.label("scale")
    m.member(0x8B)  # deltaTime
    m.op(0x5A)
    m.member(0x94)
    m.member(0x98)
    m.member(0x99)
    m.camera()
    m.destination()
    m.member(0x96)
    m.member(0xC4)  # camera.position = independent world position
    m.op(0x2A)
    return m.finish(original)


def fixed_update(original):
    m = Method()
    m.first_person_only()
    m.marker()
    m.member(0xA4)
    m.branch(0x39, "original")
    m.op(0x2A)  # keep the parked player out of the movement simulation
    return m.finish(original)


def patch(original):
    if hashlib.sha256(original).hexdigest() != ORIGINAL:
        raise ValueError("The installed assembly does not match the supported Steam build.")
    data = bytearray(original)
    # Put the two extended method bodies at the end of the PE code section.
    text = data.index(b".text\0\0\0")
    rsrc = text + 40
    reloc = rsrc + 40
    end = u32.unpack_from(data, rsrc + 20)[0]
    payload = bytearray()
    for row, builder in [(0xCE5D8, late_update), (0xCE3E0, fixed_update)]:
        start = u32.unpack_from(data, row)[0] - 0x1E00
        size = data[start] >> 2  # original tiny-format method body
        u32.pack_into(data, row, end + 0x1E00 + len(payload))
        payload.extend(builder(data[start + 1:start + 1 + size]))
        payload.extend(bytes(-len(payload) % 4))
    payload.extend(bytes(-len(payload) % 512))
    def add(offset, value):
        u32.pack_into(data, offset, u32.unpack_from(data, offset)[0] + value)
    u32.pack_into(data, text + 8, end - 0x200 + len(payload))
    add(text + 16, len(payload))
    add(u32.unpack_from(data, 0x3C)[0] + 28, len(payload))  # SizeOfCode
    for section in (rsrc, reloc):
        add(section + 20, len(payload))
    data[end:end] = payload
    return bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "undo"])
    parser.add_argument("--assembly", type=Path, default=ASSEMBLY)
    args = parser.parse_args()
    target = args.assembly
    backup = target.with_suffix(".dll.pre-noclip")
    current = target.read_bytes()
    original = backup.read_bytes() if backup.exists() else current
    modified = patch(original)
    desired = modified if args.action == "install" else original
    if current == desired:
        print("Already in the requested state.")
        return
    old_player_patch = "ad9dbfd5a9e9e5d66126c7f3e1b5977ebda3c009712ba06cbc67555f2447eb09"
    old_f8_patch = "f2ea36b2717d7ed6b6781b6d1c693f65615f096e0b9f6684abcfa6bf61bbf5bc"
    old_freecam_patch = "aab7e3ab01327e9ca65ee3928246ec62fab4a13a630c87037117f282ed0997bc"
    old_teleport_patch = "2885e738ee3c8b6c60b5b1e4de2752a96b430f3aba2c7dcc61cd4cd2d39e4c7e"
    previous_patches = (old_f8_patch, old_player_patch, old_freecam_patch, old_teleport_patch)
    if current not in (original, modified) and hashlib.sha256(current).hexdigest() not in previous_patches:
        raise SystemExit("Assembly changed since backup. Stopping.")
    if not backup.exists():
        # Publish a complete backup before replacing the live assembly.
        with tempfile.NamedTemporaryFile(dir=target.parent) as temp:
            temp.write(original)
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temp.name, backup)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        try:
            temp.write(desired)
            temp.flush()
            os.fchmod(temp.fileno(), target.stat().st_mode & 0o777)
            os.fsync(temp.fileno())
            os.replace(temp.name, target)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    print("Noclip installed." if args.action == "install" else "Original assembly restored.")


if __name__ == "__main__":
    main()
