extends RefCounted

const RIM_SHADER: Shader = preload("res://shaders/actor_rim_flash.gdshader")


static func prepare_animation(player: AnimationPlayer) -> void:
	for library_name: StringName in player.get_animation_library_list():
		var source: AnimationLibrary = player.get_animation_library(library_name)
		var local: AnimationLibrary = AnimationLibrary.new()
		for clip_name: StringName in source.get_animation_list():
			var clip: Animation = source.get_animation(clip_name)
			if clip_name in [&"idle", &"run", &"sneak_torch"]:
				clip = clip.duplicate() as Animation
				clip.loop_mode = Animation.LOOP_LINEAR
			local.add_animation(clip_name, clip)
		player.remove_animation_library(library_name)
		player.add_animation_library(library_name, local)


static func apply_rim(model: Node3D, color: Color, strength: float) -> ShaderMaterial:
	var rim: ShaderMaterial = ShaderMaterial.new()
	rim.shader = RIM_SHADER
	rim.set_shader_parameter(&"u_rim_color", color)
	rim.set_shader_parameter(&"u_rim_strength", strength)
	for child: Node in model.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = child as MeshInstance3D
		if mesh.mesh == null:
			continue
		for surface: int in range(mesh.mesh.get_surface_count()):
			var base: Material = mesh.get_active_material(surface)
			var local: Material = StandardMaterial3D.new() if base == null else base.duplicate() as Material
			local.next_pass = rim
			mesh.set_surface_override_material(surface, local)
	return rim


static func attach_socket(skeleton: Skeleton3D, socket_name: String) -> BoneAttachment3D:
	var socket: BoneAttachment3D = BoneAttachment3D.new()
	socket.bone_name = socket_name
	skeleton.add_child(socket)
	return socket


static func add_capsule(body: CharacterBody3D, radius: float, height: float) -> void:
	var shape: CapsuleShape3D = CapsuleShape3D.new()
	shape.radius = radius
	shape.height = height
	var collision: CollisionShape3D = CollisionShape3D.new()
	collision.shape = shape
	collision.position.y = height * 0.5
	body.add_child(collision)


static func hold_pose(player: AnimationPlayer, clip: StringName, seconds: float) -> void:
	player.stop(true)
	player.play(clip, 0.0)
	player.seek(seconds, true, true)
	player.pause()


static func has_clear_path(actor: Node3D, from: Vector3, to: Vector3) -> bool:
	if from.is_equal_approx(to):
		return true
	var query: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(
		from + Vector3.UP * 1.05, to + Vector3.UP * 1.05, 1
	)
	return actor.get_world_3d().direct_space_state.intersect_ray(query).is_empty()


static func steer_around_wall(actor: CharacterBody3D, heading: Vector3) -> Vector3:
	if heading.is_zero_approx():
		return Vector3.ZERO
	var origin: Vector3 = actor.global_position
	for turn: float in [0.0, 0.60, -0.60, 1.25, -1.25, 1.85, -1.85]:
		var candidate: Vector3 = heading.rotated(Vector3.UP, turn)
		var side: Vector3 = Vector3(candidate.z, 0.0, -candidate.x) * 0.46
		var end: Vector3 = origin + candidate * 1.55
		if has_clear_path(actor, origin + side, end + side) and has_clear_path(actor, origin - side, end - side):
			return candidate
	return heading


static func teammate_separation(from: Vector3, teammate: Vector3, fallback: Vector3) -> Vector3:
	var offset: Vector3 = from - teammate
	offset.y = 0.0
	var distance: float = offset.length()
	var direction: Vector3 = offset / distance if distance > 0.001 else fallback
	return direction * maxf(0.0, 1.12 - distance) * 12.0
