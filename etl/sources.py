"""Mỗi nguồn: lấy ở đâu và rút phần dữ liệu thô nào khỏi trang. Không chuẩn hóa ở đây."""
import html
import json
import re

PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|(?<!\d)(?:\+?84|0)(?:[ .-]?\d){8,10}(?!\d)")


def mask(x):
    """Che số điện thoại, email trước khi lưu."""
    if isinstance(x, str):
        return PII.sub("<an>", x)
    if isinstance(x, list):
        return [mask(v) for v in x]
    return {k: mask(v) for k, v in x.items()} if isinstance(x, dict) else x


def json_ld(page):
    for m in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            d = json.loads(m, strict=False)
        except ValueError:
            continue
        for x in d if isinstance(d, list) else d.get("@graph", [d]):
            if isinstance(x, dict) and x.get("@type") == "JobPosting" and x.get("title"):
                return x


VNW_KEYS = ("jobId jobTitle companyName workingLocations isSalaryVisible salaryMin salaryMax salaryCurrency salaryPeriod yearsOfExperience "
            "jobLevelVI skills jobFunction approvedOn expiredOn jobDescription jobRequirement").split()


def vnw(page):
    """Payload Next.js. Chỉ lấy các khóa cần, bỏ tên và email người liên hệ. Lương bị ẩn thì không lưu."""
    s = "".join(json.loads(f'"{m}"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', page))
    out = {}
    for k in VNW_KEYS:
        i = s.find(f'"{k}":')
        if i < 0:
            continue
        v = json.JSONDecoder().raw_decode(s, i + len(k) + 3)[0]
        if isinstance(v, str) and re.fullmatch(r"\$[0-9a-f]+", v):  # văn bản dài nằm ở dòng riêng, độ dài tính theo byte
            m = re.search(rf"(?<![0-9a-f]){v[1:]}:T([0-9a-f]+),", s)
            v = s[m.end():].encode()[:int(m[1], 16)].decode("utf-8", "ignore") if m else None
        out[k] = v
    if out.get("isSalaryVisible") is not True:
        out.pop("salaryMin", None), out.pop("salaryMax", None)
    return out if out.get("jobTitle") else None


# delay: số giây nghỉ trước mỗi trang, mặc định DELAY. ITviec từng trả 503 khi để 2 giây
# refetch: lastmod của nguồn có đáng tin để tải lại tin đã sửa không (VietnamWorks ghi ngày hôm nay cho mọi tin)
SITES = {
    "jobsgo": dict(robots="https://jobsgo.vn/robots.txt", sitemap="https://jobsgo.vn/sitemap-job.xml", pat="/viec-lam/", parse=json_ld, refetch=True),
    "vietnamworks": dict(robots="https://www.vietnamworks.com/robots.txt", sitemap="https://www.vietnamworks.com/sitemap/jobs.xml", pat="-jv", parse=vnw, refetch=False),
    "itviec": dict(robots="https://itviec.com/robots.txt", sitemap="https://itviec.com/twinnings_jobs_desc_vn.xml", pat="/viec-lam-it/", parse=json_ld, refetch=False, delay=5.0),
}

# API công khai của hệ thống tuyển dụng công ty. ponytail: danh sách gõ tay, thêm dòng khi tìm được công ty mới
BOARDS = [("smartrecruiters", "grab"), ("smartrecruiters", "begroup"), ("greenhouse", "opswat"), ("greenhouse", "axon"), ("greenhouse", "binance"),
          ("greenhouse", "agoda"), ("lever", "amanotes"), ("ashby", "airwallex"), ("ashby", "thoughtworks")]
VN = re.compile(r"viet ?nam|ho chi minh|hcm|ha ?noi|da nang|saigon", re.I)


def board(ats, co, get_json):
    """Trả về [(url, dữ liệu thô cùng một dạng)] cho các tin ở Việt Nam."""
    def row(url, title, loc, posted, body):
        return url, {"title": title, "company": co, "location": loc, "posted": posted, "html": html.unescape(body or "")}
    if ats == "greenhouse":
        return [row(j["absolute_url"], j["title"], j["location"]["name"], j.get("first_published") or j.get("updated_at"), j["content"])
                for j in get_json(f"https://boards-api.greenhouse.io/v1/boards/{co}/jobs?content=true")["jobs"] if VN.search(j["location"]["name"] or "")]
    if ats == "lever":
        return [row(j["hostedUrl"], j["text"], j["categories"]["location"], j.get("createdAt"),
                    j.get("description", "") + "".join(f"<p>{x['text']}</p>{x['content']}" for x in j.get("lists", [])) + (j.get("additional") or ""))
                for j in get_json(f"https://api.lever.co/v0/postings/{co}?mode=json") if VN.search(j["categories"].get("location") or "")]
    if ats == "ashby":
        return [row(j["jobUrl"], j["title"], j["location"], j.get("publishedAt"), j.get("descriptionHtml"))
                for j in get_json(f"https://api.ashbyhq.com/posting-api/job-board/{co}")["jobs"] if VN.search(j.get("location") or "")]
    base, out = f"https://api.smartrecruiters.com/v1/companies/{co}/postings", []
    for p in get_json(f"{base}?limit=100&country=vn")["content"]:
        d = get_json(f"{base}/{p['id']}")
        body = "".join(f"<p>{v.get('title', '')}</p>{v.get('text', '')}" for v in d["jobAd"]["sections"].values() if isinstance(v, dict))
        out.append(row(d["postingUrl"], p["name"], p["location"].get("city"), p.get("releasedDate"), body))
    return out
