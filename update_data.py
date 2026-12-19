Skip to content
m520jmj520-hash
warrant-filter
Repository navigation
Code
Issues
Pull requests
自動更新權證清單
自動更新權證清單 #2
Annotations
1 error and 1 warning
update-warrants
failed 1 minute ago in 12s
1s
0s
6s
2s
2s
Run python update_data.py
Traceback (most recent call last):
  File "/opt/hostedtoolcache/Python/3.10.22/x64/lib/python3.10/site-packages/requests/models.py", line 1116, in json
切換來源原因: HTTPSConnectionPool(host='brokerdj.fbs.com.tw', port=443): Max retries exceeded with url: /z/zk/zk7/zk702.djhtm (Caused by NameResolutionError("HTTPSConnection(host='brokerdj.fbs.com.tw', port=443): Failed to resolve 'brokerdj.fbs.com.tw' ([Errno -2] Name or service not known)"))
    return complexjson.loads(self.text, **kwargs)
  File "/opt/hostedtoolcache/Python/3.10.22/x64/lib/python3.10/json/__init__.py", line 346, in loads
    return _default_decoder.decode(s)
  File "/opt/hostedtoolcache/Python/3.10.22/x64/lib/python3.10/json/decoder.py", line 337, in decode
    obj, end = self.raw_decode(s, idx=_w(s, 0).end())
  File "/opt/hostedtoolcache/Python/3.10.22/x64/lib/python3.10/json/decoder.py", line 355, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "/home/runner/work/warrant-filter/warrant-filter/update_data.py", line 144, in <module>
    main()
  File "/home/runner/work/warrant-filter/warrant-filter/update_data.py", line 116, in main
    rows, issue_period, source_name = fetch_from_twse()
  File "/home/runner/work/warrant-filter/warrant-filter/update_data.py", line 77, in fetch_from_twse
    data = resp.json()
  File "/opt/hostedtoolcache/Python/3.10.22/x64/lib/python3.10/site-packages/requests/models.py", line 1120, in json
    raise RequestsJSONDecodeError(e.msg, e.doc, e.pos)
requests.exceptions.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Error: Process completed with exit code 1.
0s
0s
0s
0s
