import requests
import json
from collections import defaultdict

# url = "https://jsonplaceholder.typicode.com/posts/1"
# res = requests.get(url=url,timeout=10)
# if isinstance(res,list):
#     print(type(res))
# else:
#     print('不能这么用')
# print(res.status_code)
# # print(json.loads(res.text))
# data = json.loads(res.text)
# print(res.json)
# a = res.json()

# print(a)

# print(a['userId'])
# print(data['userId'])
# json_data = {
#     "title":"sb",
#     "sub_title":"first",
#     "msg":[1,2,3,4,5],
#     "dict":{"a":1,"b":2,"c":34}
#     }
# points = [
#     {"time": 1, "link": "A"},
#     {"time": 2, "link": "A"},
#     {"time": 3, "link": "B"}
# ]

# # 目标：变成
# # A: (1,2)
# # B: (3,3)
# link2points = defaultdict(list)
# for item in points:
#     time = item['time']
#     link = item['link']
#     link2points[link].append(time)

# def request_action(url,method='get',param=None,json=None):
#     try:
#         if method == 'get':
#             res = requests.get(url,params=param,timeout=10)
#         elif method == 'post':
#             res = requests.post(url,data=json)
#         else:
#             print("不支持的方法")
#         print(f"状态码：{res.status_code}")
#         res.raise_for_status()
#         try:
#             return res.json()
#         except Exception as e:
#             print(f'出错了{e}')
#             return res.text
#     except Exception as e:
#         print('请求异常',e)
#         return None
# params = {
#     'id':'sff',
#     'pwd':'1231412'
# }
# res_get = request_action(url,method='get',param=params)

# data_for_post = {'name':'fsf123',
#                  'pwd':'fsdff',
#                  'data':[1,32,423,123]}
# res_post= request_action(url,method='post',json=data_for_post)

from kafka import KafkaProducer,KafkaConsumer
import json 
import threading
import time
def run_producer():
    producer = KafkaProducer(
        bootstrap_servers = "192.168.136.128:9092",
        value_serializer = lambda v: json.dumps(v).encode("utf-8")
    )
    for i in range(5):

        msg = {"id":i, "traj":"12341",
            "file_url":"cos:xxxx"}

        producer.send("test_topic",msg)
        
        print(f"{i}发送成功")
        time.sleep(1)   
    producer.flush()
def run_consumer():
    consumer = KafkaConsumer(
        "test_topic",
        bootstrap_servers = "192.168.136.128:9092",
        group_id = "test-group",
        auto_offset_reset = "earliest",
        enable_auto_commit = True,
        value_deserializer = lambda v: json.loads(v.decode("utf-8"))
        )

    for msg in consumer:
        print("收到消息")
        print(f"partition:{msg.partition}")
        print(f"offset:{msg.offset}")
        print(f"value:{msg.value}")

if __name__ == "__main__":
    t1 = threading.Thread(target=run_producer)
    t2 = threading.Thread(target=run_consumer)

    t2.start()
    time.sleep(2)
    t1.start()