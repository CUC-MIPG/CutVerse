完整流程

  1. AI Run: yield cua_request(requestType="excel_snapshot", params={...})
     ↓
  2. Backend: yield cua_request（透传）
     → interaction_manager.wait_for_result(requestId)
     ↓
  3. Frontend: 收到 cua_request 事件
     → POST /execute_cua_request（完整事件）
     ↓
  4. Local Engine: /execute_cua_request 端点
     → route_and_execute_cua_request()
     ├─ 路由：excel_snapshot → controller: excel, action: get_snapshot
     ├─ 参数映射：specific_sheet → sheet_name
     └─ 执行：ExcelController.get_snapshot(mapped_params)
     ↓
  5. Local Engine: 返回 {"success": true, "data": {...}}
     ↓
  6. Frontend: POST /workflow/callback
     {"requestId": "req_xxx", "result": {...}}
     ↓
  7. Backend: interaction_manager.submit_result(requestId, result)
     → wait_for_result() 被唤醒
     ↓
  8. Backend: POST /ai-run/request-response/{requestId}
     {"data": {...}, "error": null}
     ↓
  9. AI Run: request_manager.resolve_request(requestId, data)
     → Future 被唤醒

  ---
  优势

  ✅ Frontend 零业务逻辑：只做事件转发
  ✅ Backend 零业务逻辑：只做等待和回调
  ✅ 所有逻辑在 Local Engine：路由、映射、执行
  ✅ 易于扩展：新增 request type 只需修改 CUA_REQUEST_MAPPING
  ✅ 关注点分离：每层职责清晰