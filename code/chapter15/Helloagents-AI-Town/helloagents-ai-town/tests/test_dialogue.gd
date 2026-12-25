# 在项目目录运行 godot --headless --script res://tests/test_dialogue.gd
extends SceneTree

# 拦截出站请求，响应仍通过 APIClient 和场景的真实信号处理。
class OfflineChat extends Node:
	var sent = 0
	var cancelled = false

	func send_chat(_npc: String, _message: String):
		sent += 1

	func cancel_chat():
		cancelled = true

var failures = 0

func _initialize():
	run.call_deferred()

func check(ok: bool, description: String):
	if not ok:
		push_error(description)
		failures += 1

func run():
	var ui = load("res://scenes/dialogue_ui.tscn").instantiate()
	root.add_child(ui)
	var chat = OfflineChat.new()
	ui.add_child(chat)
	ui.api_client = chat
	var request = root.get_node("APIClient").http_chat
	var headers = PackedStringArray()

	ui.start_dialogue("张三")
	ui.player_input.text = "你好"
	ui.send_button.pressed.emit()
	ui.player_input.text = "下一条"
	ui.player_input.text_submitted.emit("下一条")
	check(chat.sent == 1 and ui.player_input.text == "下一条", "等待期间重复回车应保留草稿")

	var reply = JSON.stringify({"success": true, "npc_name": "张三", "message": "你好呀"})
	request.request_completed.emit(HTTPRequest.RESULT_SUCCESS, 200, headers, reply.to_utf8_buffer())
	check(ui.dialogue_text.get_parsed_text().contains("你好呀"), "应显示回复")
	check(not ui.send_button.disabled, "成功后应允许继续发送")

	ui.send_message()
	request.request_completed.emit(HTTPRequest.RESULT_TIMEOUT, 0, headers, PackedByteArray())
	check(not ui.send_button.disabled and ui.dialogue_text.get_parsed_text().contains("超时"), "超时后应允许重试")
	check(not ui.dialogue_text.get_parsed_text().contains("等待回复"), "对话记录不应残留等待提示")

	ui.player_input.text = "重试"
	ui.send_message()
	ui.hide_dialogue()
	check(chat.cancelled and not ui.send_button.disabled, "关闭对话应取消请求并恢复发送按钮")
	print("dialogue checks failed: ", failures)
	quit(1 if failures else 0)
