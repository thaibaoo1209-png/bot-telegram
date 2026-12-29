"""Danh sách quote truyền cảm hứng cho lệnh /quote."""

import random

QUOTES: tuple[tuple[str, str], ...] = (
    ("Hành trình vạn dặm bắt đầu từ một bước chân nhỏ.", "Lão Tử"),
    ("Cách tốt nhất để dự đoán tương lai là tự tay kiến tạo ra nó.", "Peter Drucker"),
    ("Đừng đợi hoàn hảo rồi mới bắt đầu; hãy bắt đầu để trở nên tốt hơn.", "Khuyết danh"),
    ("Thành công là tổng hợp của những nỗ lực nhỏ lặp đi lặp lại mỗi ngày.", "Robert Collier"),
    ("Kỷ luật là cây cầu nối giữa mục tiêu và thành tựu.", "Jim Rohn"),
    ("Học từ ngày hôm qua, sống cho ngày hôm nay, hy vọng vào ngày mai.", "Albert Einstein"),
    ("Không có gì là không thể với một tâm trí sẵn sàng cố gắng.", "Khuyết danh"),
    ("Sự kiên trì đánh bại tài năng khi tài năng không kiên trì.", "Tim Notke"),
    ("Hãy làm điều bạn có thể, với những gì bạn có, ngay tại nơi bạn đang đứng.", "Theodore Roosevelt"),
    ("Chất lượng không phải là một hành động, đó là một thói quen.", "Aristotle"),
    ("Khó khăn nào cũng chỉ là bài kiểm tra xem bạn muốn điều đó đến mức nào.", "Randy Pausch"),
    ("Một năm sau bạn sẽ ước rằng mình đã bắt đầu ngay hôm nay.", "Karen Lamb"),
    ("Thời gian của bạn có hạn, đừng lãng phí nó để sống cuộc đời của người khác.", "Steve Jobs"),
    ("Chỉ có một cách để tránh bị chỉ trích: đừng làm gì, đừng nói gì và đừng là gì cả.", "Aristotle"),
    ("Hãy đặt câu hỏi hay hơn để nhận được những câu trả lời hay hơn.", "Tony Robbins"),
    ("Mỗi chuyên gia đều từng là một người mới bắt đầu.", "Helen Hayes"),
    ("Thay vì chờ cơ hội đến, hãy học cách tự tạo ra cơ hội.", "Chris Grosser"),
    ("Người biết đủ là người giàu có nhất.", "Lão Tử"),
    ("Đọc sách giúp bạn sống thêm nhiều cuộc đời mà không cần đi xa.", "George R. R. Martin"),
    ("Ngã bảy lần, đứng dậy tám lần.", "Tục ngữ Nhật Bản"),
    ("Nếu bạn muốn đi nhanh, hãy đi một mình; nếu muốn đi xa, hãy đi cùng nhau.", "Tục ngữ châu Phi"),
    ("Bình tĩnh trước khó khăn chính là nửa con đường đi tới giải pháp.", "Khuyết danh"),
    ("Sự tập trung nói 'có' với điều quan trọng và 'không' với hàng trăm ý tưởng hay khác.", "Steve Jobs"),
    ("Tương lai phụ thuộc vào những gì bạn làm hôm nay.", "Mahatma Gandhi"),
    ("Niềm vui nằm trong chính hành trình chinh phục, không chỉ ở đích đến.", "Khuyết danh"),
)


def get_random_quote() -> tuple[str, str]:
    """Trả về ngẫu nhiên một cặp (nội dung quote, tác giả)."""
    return random.choice(QUOTES)
