import requests

server_url = "http://54.186.99.156:8080"

def retrieve_user_and_trace_id(query: str, user_id: str, trace_id: str):
    # 发送检索请求到 TraceRAG API

    filters = []
    if user_id:
        filters.append(["username", user_id])
    if trace_id:
        filters.append(["trace_id", trace_id])
    # if filter_fields:
    #     filters.append(filter_fields)

    response = requests.post(
        f"{server_url}/get_trace",
        json={
            "query": query,
            "metadata_filters": filters,
            "top_k": 1
        }
    )

    # 打印结果
    if response.status_code == 200:
        print(f"Found {len(response.json()["nodes"])} nodes")
        print(response.json()["nodes"][0]['text'])
    else:
        print(f"错误: {response.status_code}")
        print(response.text)

    return response.json()["nodes"][0]['metadata']['username'], response.json()["nodes"][0]['metadata']['trace_id']