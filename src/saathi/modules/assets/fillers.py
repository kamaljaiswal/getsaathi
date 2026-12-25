"""Small words around the name of a thing, and words for places, in three languages."""

FILLER = set("""the a an one ones this that it its is on in at by of to near next with my our your and please number no nambar machine machines
wala wali wale waala du adu idu hai ka ki ke ko ka paas mein hattira alli iro irodu iruva iro du ide only i mean ya yes haan haudu sir ji bhai
नंबर वाला वाली वाले के की का पास में है ಹತ್ತಿರ ನಂಬರ್ ಅದು ಇದು ಇದೆ""".split())
POINTS = set("one ones wala wali wale waala du adu idu वाला वाली वाले".split())      # "the hall one", "hall wala"
DENIED = {"alla", "nahi", "nahin", "ಅಲ್ಲ", "नहीं"}
CORRECTS = set("no not nahi nahin beda alla sorry wait actually नहीं ಬೇಡ ಅಲ್ಲ".split())
PLACES = {"darwaza": "door", "darwaze": "door", "bagilu": "door", "baagilu": "door", "दरवाज़े": "door", "दरवाजे": "door", "ಬಾಗಿಲು": "door",
          "khidki": "window", "kitaki": "window", "kitki": "window", "खिड़की": "window", "ಕಿಟಕಿ": "window",
          "beech": "middle", "madhya": "middle", "naduve": "middle", "बीच": "middle", "ಮಧ್ಯ": "middle", "ನಡುವೆ": "middle"}
