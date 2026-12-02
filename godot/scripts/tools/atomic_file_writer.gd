class_name AtomicFileWriter
extends RefCounted

static var _seq: int = 0


static func write_exclusive_bytes(dest_path: String, bytes: PackedByteArray) -> Error:
	var target: String = ProjectSettings.globalize_path(dest_path).simplify_path()
	var dir_path: String = target.get_base_dir()
	var file_name: String = target.get_file()
	if dir_path.is_empty() or file_name.is_empty():
		return ERR_INVALID_PARAMETER
	if _entry_exists(dir_path, file_name):
		return ERR_ALREADY_EXISTS

	_seq += 1
	var tmp_path: String = dir_path.path_join(
		".%s.%d.%d.%d.tmp" % [file_name, OS.get_process_id(), Time.get_ticks_usec(), _seq]
	)
	var file: FileAccess = FileAccess.open(tmp_path, FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	var stored: bool = file.store_buffer(bytes)
	var write_err: Error = file.get_error()
	file.close()
	if not stored or write_err != OK:
		DirAccess.remove_absolute(tmp_path)
		return write_err if write_err != OK else ERR_FILE_CANT_WRITE

	# Verify post-close byte count on disk so buffered fclose() short writes cannot be published.
	var verify: FileAccess = FileAccess.open(tmp_path, FileAccess.READ)
	var written_len: int = verify.get_length() if verify != null else -1
	if verify != null:
		verify.close()
	if written_len != bytes.size():
		DirAccess.remove_absolute(tmp_path)
		return ERR_FILE_CANT_WRITE

	var publish_err: Error = _link_exclusive(tmp_path, target, dir_path, file_name)
	DirAccess.remove_absolute(tmp_path)
	return publish_err


static func _link_exclusive(
		tmp_path: String, target: String, dir_path: String, file_name: String
) -> Error:
	if OS.has_feature("macos") or OS.has_feature("linuxbsd"):
		var output: Array = []
		var exit_code: int = OS.execute(
			"python3",
			PackedStringArray(["-B", "-c", "import os,sys; os.link(sys.argv[1], sys.argv[2])", tmp_path, target]),
			output,
			true
		)
		if exit_code == 0:
			return OK
		return ERR_ALREADY_EXISTS if _entry_exists(dir_path, file_name) else ERR_CANT_CREATE
	if OS.has_feature("windows"):
		var output: Array = []
		var exit_code: int = OS.execute(
			"fsutil",
			PackedStringArray(["hardlink", "create", target.replace("/", "\\"), tmp_path.replace("/", "\\")]),
			output,
			true
		)
		if exit_code == 0:
			return OK
		return ERR_ALREADY_EXISTS if _entry_exists(dir_path, file_name) else ERR_CANT_CREATE
	return ERR_UNAVAILABLE


static func _entry_exists(dir_path: String, file_name: String) -> bool:
	var dir: DirAccess = DirAccess.open(dir_path)
	if dir == null:
		return false
	return dir.file_exists(file_name) or dir.dir_exists(file_name) or dir.is_link(file_name)
