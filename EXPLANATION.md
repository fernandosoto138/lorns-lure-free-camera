# How the Lorn’s Lure free-camera mod works

Press the top-row **1** key to start free flight. The player stays in place while you move the camera through the level. Press **1** again to move the player to the camera and resume play. Choose open space for the destination. The mod does not test whether the player fits there.

The project has one Python script. It does two jobs at different times. At installation time, Python writes two method bodies into a copy of the game assembly. At game time, Unity runs those methods. You can close the terminal after installation. For the commands and controls, see the [README](README.md). For the implementation, see [lorns_noclip.py](lorns_noclip.py).

## How the design developed

### Identify the game build

The Steam installation contained a Linux executable, `UnityPlayer.so`, a `MonoBleedingEdge` directory, and a `Managed` directory. These files identified the native Linux Unity build and its Mono runtime. Mono runs managed code. The game stores much of that code in `Managed/Assembly-CSharp.dll`.

The investigation started with the game files. A running process was unnecessary. The gameplay settings contained an explorer mode, but the inspection did not establish a setting for free flight. The assembly also contained types named `FlyCam` and `ExplorationCamera`. A type name alone cannot tell us whether a gameplay scene uses that type. The next step was to find the controller that owns the player's camera and the component that moves the player's body.

The investigation used Mono's metadata tables to identify types, methods, and fields. It also examined the instructions in selected methods. This revealed three useful connections:

- The first-person controller exposes the gameplay camera through `cameraTransform`.
- The movement component exposes the capsule collider. The collider gives access to the attached rigidbody. The rigidbody represents the player's body in the physics simulation.
- The movement component has a `Pause` method. Its arguments control the pause state and the restoration of velocity.

### Use player feedback to select the final behavior

| Revision | Observation | Design change |
| --- | --- | --- |
| Player movement with F8 | F8 also activated the game's RGSS color effect. | Move the toggle to Left Alt + N. |
| Player movement with Left Alt + N | The player could stop moving while the view stayed attached. The exact cause of that failure was not confirmed. | Control the gameplay camera directly. Park the player during flight. |
| Independent camera | Flight worked in play. On exit, the camera returned to the parked player. | Use the final camera position to calculate a new position for the body. |
| Teleport on exit | The two-key shortcut was inconvenient. | Use a single press of the top-row 1 key. Keep the teleport calculation. |

The installer patches the assembly on disk. This design permits a local installation with Python's standard library and the user's own game files. It also makes the installer specific to one assembly layout. A different layout requires another inspection.

## What happens during play

### Enter free flight

The patch adds a check to `BaseFirstPersonController.LateUpdate`. This method runs during a frame. It has access to the camera that the controller already uses. The patch reads key code 49 with a key-down check. Holding **1** across several frames produces one toggle.

On entry, the patch checks the camera, the controller's pause state, and the rigidbody. An absent camera, a paused controller, or a body that is already kinematic prevents entry. A kinematic body is a body whose movement scripts can control directly. These checks keep the mod from taking control during those conditions.

The patch then creates two empty Unity game objects. It uses their transforms to store two positions. This arrangement uses fields and methods that already exist in the assembly.

| Object | Stored value | Use |
| --- | --- | --- |
| A child of the player named `teleportPlayer` | The camera's original local position | Its presence marks free flight as active. Its stored value restores the normal camera offset on exit. |
| The first child of `teleportPlayer` | The free camera's destination in world coordinates | Each frame reads and updates this value. |

A **local position** normally describes a point relative to a parent. A **world position** describes a point in the level. The distinction matters for the second object. The patch uses its `localPosition` field as storage for three numbers in world coordinates. It never reads that object's resulting world position. Thus, a turn of the player cannot rotate the stored destination around the player.

The patch calls `CharacterMovement.Pause(true, false)`. The movement component parks the body. A second change affects `BaseCharacterController.FixedUpdate`, which normally handles movement during a physics step. It returns early when the controller is a first-person controller and the marker exists. Other controllers follow the original method. The mod does not change the collision rules for the level.

### Move the camera each frame

The camera keeps its place in the game object's hierarchy. The game continues to provide the view direction. The patch gives the camera an independent world position in `LateUpdate`. This is how the view can leave the player without creating a second rendering camera.

For each frame in free flight, the patch does the following:

1. Read the stored destination. Start a direction vector at zero.
2. Add the camera's forward direction for W. Subtract it for S.
3. Add the camera's right direction for D. Subtract it for A.
4. Add world up for Space. Subtract it for Left Ctrl.
5. Select a speed of 12 game units per second. Use 40 while Left Shift is down.
6. Multiply the direction by the speed and by `Time.deltaTime`. Add the result to the destination.
7. Save the new destination. Set the gameplay camera's world position to that point.

W follows the direction of view. If you look up, W also moves you up. Space always moves you along the world's vertical axis. The patch sums the directions without normalizing the result. For example, W and D together give more total speed than W alone.

At 60 frames per second, one frame lasts approximately 1/60 second. Holding only W at speed 12 gives a displacement of approximately 0.2 game units in that frame. At 30 frames per second, the same calculation gives approximately 0.4 units per frame. Both examples give approximately 12 units in one second.

### Place the player at the destination

The camera represents the player's eye position. The rigidbody has its own origin. Assigning the eye position directly to the body would introduce an error equal to the offset between those two points.

On the second key press, the patch first restores the camera's saved local position on the player. It can now read the world position of the eyes on the normal camera rig. The free-flight destination is still available in the marker's child.

```text
displacement      = free_camera_destination - restored_eye_position
new_body_position = current_body_position + displacement
```

For example, suppose the body is at `(10, 20, 30)`. After the camera offset is restored, the eyes are at `(10, 22, 30)`. The destination is `(40, 32, 50)`. The displacement is `(30, 10, 20)`. The patch places the body at `(40, 30, 50)`. The eyes then reach `(40, 32, 50)`. If the destination already equals the restored eye position, the displacement is zero.

The patch sets `Rigidbody.position` while the body is still parked. It requests destruction of the marker and calls `CharacterMovement.Pause(false, false)`. This resumes normal movement without restoring the velocity from before flight. The original camera method can then run. If you exit in open air, normal physics can make the player fall.

## How the installer changes the assembly

### Build the instructions

The DLL contains Common Intermediate Language (CIL) instructions. CIL uses an evaluation stack. An instruction can put a value on the stack. A later instruction can use that value as an argument. For example, the teleport code puts the rigidbody on the stack and duplicates that reference. It uses one reference to obtain the current position. It keeps the other for the final position setter.

The Python class `Method` builds instruction bytes in memory. Its `member` and `game` methods emit calls. A **metadata token** identifies the method to call within this assembly. For example, the patch uses `0x0A000382` for the setter of `Rigidbody.position`. These numbers have meaning in the supported assembly.

A branch can refer to a label before the builder knows the label's final position. The builder records the branch location and the label name. After it emits the instructions, `finish` fills each branch operand with the distance from the end of that operand to the target. It also appends the original method instructions. A branch to `original` runs those instructions. The active flight path can return early.

### Store the two method bodies

The managed DLL uses the Portable Executable (PE) file format, including on this Linux build. A method definition contains a relative virtual address (RVA). This address identifies the method body when the loader maps the image into memory. The installer must distinguish this address from a byte offset in the file.

The two original method bodies use a small header that encodes the instruction length in one byte. The replacements need more space. The installer performs the following operations in memory:

1. Check the SHA-256 digest of the original assembly.
2. Read the original method addresses from the two known method-definition rows. Convert them to file offsets using the mapping for this build.
3. Read each original instruction sequence. Build a replacement with a larger header, the free-camera instructions, and the original sequence.
4. Place the replacements at the end of the code section. Align each body to a four-byte boundary. Pad the added block to a multiple of 512 bytes.
5. Update the two method-definition addresses. Update the code size, the code section dimensions, and the file offsets of the following resource and relocation sections.

Existing callers still refer to the same method definitions. The new addresses lead them to the replacement bodies. The fixed offsets, metadata tokens, original header format, and section layout all depend on this build. Changing the expected hash alone cannot establish compatibility with a new release.

### Install, upgrade, and undo

The script reads the target file and looks for a sibling backup named `Assembly-CSharp.dll.pre-noclip`. When the backup exists, the script uses it as the original input. Otherwise, it uses the current file. The input must match the supported original digest.

| Condition | Installer action |
| --- | --- |
| The current file already equals the requested result. | Report that the requested state already exists. |
| The current file is the supported original. | Create the backup if necessary. Install the generated assembly when requested. |
| The backup is valid and the current file matches a recognized older patch. | Generate the current patch from the backup, or restore the backup for `undo`. |
| The current file contains an unknown change relative to a valid backup. | Stop before replacing the target. |
| The original input fails the digest check. | Stop before generating a replacement. |

For the first backup, the installer writes the original bytes to a temporary file in the target directory. It flushes the file and calls `fsync`. It then creates a hard link with the backup name. For the target, it writes another temporary file, copies the current permission bits, flushes the data, and uses `os.replace` to replace the target. This prevents readers from opening a partly written replacement at the target path. Quit the game before you run either command. A running game can still use the assembly that it loaded at startup.

## How to verify a change

### Check the file operations on a copy

Start with the supported original assembly. An existing backup from this installer is suitable if its digest matches the README. Run these commands from the repository directory. Replace the first path with the path to your original assembly.

```sh
original="/path/to/original/Assembly-CSharp.dll"
work=$(mktemp -d)
target="$work/Assembly-CSharp.dll"
cp "$original" "$target"

python3 lorns_noclip.py install --assembly "$target"
sha256sum "$target"
python3 lorns_noclip.py install --assembly "$target"
python3 lorns_noclip.py undo --assembly "$target"
cmp "$original" "$target"
```

Compare the printed digest with the top-row 1 build in the README. The second install should report that the requested state already exists. A successful `cmp` returns exit status zero and prints nothing. These checks reproduced the listed digest and restored the original bytes on a disposable copy.

### Check behavior in the game

Earlier play testing confirmed independent camera movement. Mono method verification also checked the two modified methods during development. The file checks above establish installation and restoration. The following play checks cover the final key binding and teleport behavior. In-game confirmation of this final combination is pending.

1. Stand still in an open area. Note a nearby landmark at eye level.
2. Press **1**, release it, and press it again without moving. Check the view and the player's position against the landmark.
3. Enter free flight again. Fly through a wall. Stop in open space above a walkable surface on the other side.
4. Press **1** to exit. Walk a few steps. Check that walking starts on the destination side of the wall.
5. Enter and exit once more. Check that the camera follows the player during normal walking.

If the assembly digest changes after a game update, repeat the method and layout inspection on the new original. Recheck the camera reference, the pause behavior, and both method bodies. Repeat the file checks and the play checks before describing that build as supported.
