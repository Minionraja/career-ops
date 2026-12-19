import json, collect
from concurrent.futures import ThreadPoolExecutor
li = collect.linkedin()
with ThreadPoolExecutor(6) as ex:
    for n, (j, desc) in enumerate(ex.map(collect.li_detail, li)):
        collect.add("LinkedIn", j["title"], j["company"], j["location"], j["url"], j["posted"], desc)
        if n % 200 == 0: print(f"details {n}/{len(li)}", flush=True)
json.dump(list(collect.jobs.values()), open("raw_li.json", "w"))
print("TOTAL", len(collect.jobs))
