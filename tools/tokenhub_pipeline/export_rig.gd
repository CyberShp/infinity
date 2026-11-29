extends SceneTree

# Convert the cloud FBX for GLB inspection without changing the rig.
func _initialize():
    var args = OS.get_cmdline_user_args()
    var fbx = FBXDocument.new()
    var source = FBXState.new()
    var err = fbx.append_from_file(args[0], source)
    if err != OK:
        quit(err)
        return
    var root_node = fbx.generate_scene(source)
    if root_node == null:
        quit(1)
        return
    var doc = GLTFDocument.new()
    var target = GLTFState.new()
    err = doc.append_from_scene(root_node, target)
    if err == OK:
        err = doc.write_to_filesystem(target, args[1])
    root_node.free()
    quit(err)
