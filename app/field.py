"""Đoán ngành của tin từ tên việc, để chọn hình minh họa. Đoán sai chỉ làm sai hình."""
import re

from etl.transform import fold

# Mẫu dò trên tên việc đã bỏ dấu. Từ nào xuất hiện sớm nhất trong tên thì lấy ngành đó.
RULES = {
    "software": r"software|phan mem|developer|lap trinh\w*|dev|devops|devsecops|back ?end|front ?end|full ?stack|it|cntt|cong nghe thong tin|tester|test|testing|sdet|(qa|qc) (engineer|automation|manual|intern|tester)|scrum|product (owner|manager|business)|project manager|business analyst|^ba|bridge|brse|erp|sap|oracle|(solutions?|software|technical|cloud|enterprise|system) (architect|engineer)|tech(nical)? lead\w*|web|mobile|ios|android|cloud|site reliability|sre|embedded|firmware|java|php|python|golang|react\w*|node\w*|unity|game|blockchain|platform|salesforce",
    "data": r"data|du lieu|machine learning|ai|ml|analytics|bi|etl|scientist|computer vision|llm|agentic|tri tue nhan tao",
    "security": r"security|infosec|bao mat|an ninh mang|an toan thong tin|network|mang may tinh|quan tri mang|quan tri( vien)? he thong|system admin\w*|vien thong|pentest\w*",
    "design": r"designer|design|thiet ke|ui ux|graphic|do hoa|hoa si|3d|artist|animator|video|quay phim|nhiep anh",
    "sales": r"kinh doanh|sales?|ban hang|telesales?|business development|account (manager|executive)|cua hang|thu ngan|cashier|store|retail|bat dong san|doi tac|partnerships?",
    "marketing": r"marketing|truyen thong|content|seo|brand|thuong hieu|media|social|community|events?|su kien|digital|copywriter|quang cao|thuong mai dien tu|e ?commerce|tiktok|livestream|public affairs|growth",
    "finance": r"ke toan|kiem toan|account(ant|ing)|audit\w*|tai chinh|financ\w+|controllership|treasury|tin dung|credit|tax|quyet toan|(tu van|chuyen vien) thue",
    "office": r"nhan su|hr|hanh chinh|tuyen dung|recruit\w*|talent|admin|van phong|le tan|receptionist|thu ky|secretary|nhap lieu|data entry|phap (che|ly)|legal|compliance|phien dich|bien dich|translator|interpreter|payroll|human resources?",
    "service": r"cham soc khach hang|cskh|customer (service|support|success|care|experience)|ho tro khach hang|call center|tong dai\w*",
    "factory": r"san xuat|co khi|mechanical|manufactur\w+|production|cong nhan|van hanh|bao tri|maintenance|dien (cong nghiep|tu|lanh|nuoc)|(ky su|tho|ky thuat) dien|electri\w+|electronics?|tu dong hoa|automation|robot\w*|chat luong|quality|qa|qc|pqa|kcs|han|cnc|cad|hse|ehs|nha may|factory|plant|footwear|may|son|ky su thiet ke|thiet ke (co khi|khuon)|(mechanical|physical) design|thiet bi|shift supervisor|^tho",
    "building": r"xay dung|kien truc|cong trinh|cong truong|construction|civil|thi cong|ha tang|bim|mep|du toan|noi that|structural|trac dia",
    "logistics": r"kho|logistics?|giao (nhan|hang)|van (chuyen|tai(?! chinh))|xuat nhap khau|xnk|import|export|shipper|(tai|lai) xe|driver|warehouse|supply chain|chuoi cung ung|mua hang|purchas\w+|procurement|thu mua|sourcing|wms",
    "hotel": r"nha hang|khach san|hotel|restaurant|phuc vu|bep|chef|barista|pha che|bartender|buong phong|housekeep\w+|resort|spa|du lich|tour|travel|tiep vien|f b",
    "health": r"duoc (si|pham)|trinh duoc|bac si|dieu duong|y (ta|te|si)|benh vien|nha khoa|pharma\w*|medical|clinical|nurse|doctor|xet nghiem",
    "education": r"giao vien|giang vien|teacher|gia su|tutor|lecturer|giao vu|dao tao|trainer|training|academic|tieng anh tre em",
}
RX = {k: re.compile(rf"\b(?:{v})\b") for k, v in RULES.items()}
FIELDS = (*RULES, "other")


def field(title, it=False):
    """it: tin từ trang chuyên về IT, không rõ ngành thì coi là phần mềm."""
    s = fold(title)
    hits = [(m.start(), -len(m[0]), k) for k, rx in RX.items() if (m := rx.search(s))]
    best = min(hits)[2] if hits else "other"
    if it and best in ("other", "factory", "office"):
        return "software"
    if best == "other":  # không có từ rõ ngành thì đoán theo từ chung
        return "factory" if re.search(r"\b(ky su|ky thuat|technician)\b", s) else "software" if re.search(r"\bengineer(ing)?\b", s) else "office" if re.search(r"\b(tro ly|assistant)\b", s) else best
    return best
