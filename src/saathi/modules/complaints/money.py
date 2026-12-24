"""What a repair cost, from a person's own words."""
import re

from agentkit.drafts import asking, split

NOTHING = set("no none nothing nil zero free nahi nahin kuch illa beda yenu enu koi charge charged charges paisa paise hana money they it was "
              "did not dont take took any bilkul muft anything un de liya leelilla tagondilla नहीं कुछ मुफ़्त मुफ्त ಇಲ್ಲ ಏನೂ ಫ್ರೀ".split())
SAYS_NOTHING = set("no none nothing nil zero free nahi nahin illa not dont muft नहीं मुफ़्त मुफ्त ಇಲ್ಲ ಫ್ರೀ".split())
TIMES = {"k": 1000, "thousand": 1000, "hazar": 1000, "hazaar": 1000, "saavira": 1000, "savira": 1000, "हज़ार": 1000, "हजार": 1000, "ಸಾವಿರ": 1000,
         "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "लाख": 100_000, "ಲಕ್ಷ": 100_000,
         "hundred": 100, "sau": 100, "nooru": 100, "सौ": 100, "ನೂರು": 100}
AROUND = set("""rs rupees rupee rupaye rupaya rupai inr only just yes yeah haan ha haudu ji ok they he it was is the a for of to total cost costs charged charge charges
took take asked paid pay bill amount visit service repair liya liye le liye diya diye lage laga kiya tagondru kotte kottiddini about sir madam
रुपये रुपए रुपया हाँ लिया लिए दिया दिए लगे ರೂಪಾಯಿ ರೂ ಹೌದು ತಗೊಂಡ್ರು ಕೊಟ್ಟೆ""".split()) | set(TIMES)
NUMBER = re.compile(r"(?<![\d,])(?<!\d\.)(\d{1,3}(?:,\d{2,3})+|\d{1,6})(\.\d{1,2})?(?![\d])\s*([^\s\d.,!?/-]*)")


def amount(text: str) -> str | None:
    """"0" for "no, nothing", "1500" for "Rs 1,500". None if they said neither, two numbers, or a number of something else."""
    if asking(text):
        return None
    found = [(m[1].replace(",", "") + (m[2] or ""), m[3].lower()) for m in NUMBER.finditer(text)]
    words = set(split(text))
    if len(found) == 1:
        n, unit = found[0]
        rest = set(split(NUMBER.sub(r" \3 ", text)))
        return f"{float(n) * TIMES.get(unit, 1):.2f}".removesuffix(".00") if rest <= AROUND else None
    return "0" if not found and words & SAYS_NOTHING and words <= NOTHING else None


def say(amount) -> str:
    return f"Rs {float(amount):,.2f}".removesuffix(".00")
