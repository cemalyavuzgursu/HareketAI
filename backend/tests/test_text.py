from app.text import name_key, normalize_email


def test_name_key_turkish():
    assert name_key("SATIŞ") == name_key("Satış") == "satış"
    assert name_key("İnsan  Kaynakları ") == "insan kaynakları"
    assert name_key("IŞIK") == "ışık"


def test_normalize_email():
    assert normalize_email("  Ali@Hareket.com.TR ") == "ali@hareket.com.tr"
