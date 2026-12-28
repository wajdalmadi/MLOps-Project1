"""Bilingual excerpts based on app/main.py, app/schemas.py and src/train.py."""
import re

DOCS = {
    "features": (
        "features inputs measurements fields radius texture area perimeter مدخلات المدخلات الخصائص خصائص القياسات ميزات الميزات",
        "The API needs 30 named, finite numbers inside features. Order does not matter.",
        "تحتاج الواجهة إلى 30 قيمة رقمية منتهية بأسمائها داخل features، ولا يهم ترتيبها.",
    ),
    "labels": (
        "labels label classes class_id malignant benign تصنيفات التصنيفات الفئات فئات حميد خبيث",
        "Class 0 means Malignant and class 1 means Benign.",
        "الفئة 0 تعني خبيث والفئة 1 تعني حميد.",
    ),
    "probability": (
        "probability probability_malignant score الاحتمال احتمال احتمالية",
        "probability_malignant is the model’s probability for class 0, between 0 and 1.",
        "يمثل probability_malignant احتمال الفئة 0 حسب النموذج، ويتراوح بين 0 و1.",
    ),
    "dataset": (
        "training data dataset trained source البيانات بيانات تدريب التدريب",
        "Part 1 uses the Wisconsin breast cancer dataset from scikit-learn.",
        "يستخدم الجزء الأول مجموعة بيانات ويسكونسن لسرطان الثدي من scikit-learn.",
    ),
    "health": (
        "health ready availability status جاهزية حالة فحص",
        "GET /health checks whether the production model can be loaded.",
        "يتحقق GET /health من إمكانية تحميل نموذج الإنتاج.",
    ),
}


def retrieve(question: str, ar: bool) -> dict[str, str]:
    words = set(re.findall(r"\w+", question.lower()))
    scores = {key: len(words.intersection(doc[0].split())) for key, doc in DOCS.items()}
    return {key: DOCS[key][2 if ar else 1]
            for key in sorted(scores, key=scores.get, reverse=True) if scores[key]}
