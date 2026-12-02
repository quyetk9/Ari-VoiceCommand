# 🎙️ Ari — Trợ lý giọng nói AI mã nguồn mở cho Windows

<div align="center">
  <img src="docs/assets/ari-idle.gif" width="180" alt="Nhân vật trợ lý máy tính Ari" />
  <p><strong>Nói chuyện với PC của bạn. Ari lắng nghe, trả lời và hoàn thành công việc trên máy tính.</strong></p>
  <p>
    <a href="https://github.com/DO0OG/Ari-VoiceCommand/releases/latest"><img src="https://img.shields.io/github/v/release/DO0OG/Ari-VoiceCommand?display_name=tag&sort=semver" alt="Bản phát hành mới nhất" /></a>
    <a href="https://github.com/DO0OG/Ari-VoiceCommand/stargazers"><img src="https://img.shields.io/github/stars/DO0OG/Ari-VoiceCommand?style=flat&logo=github" alt="Số sao GitHub" /></a>
    <a href="https://app.codacy.com/gh/DO0OG/Ari-VoiceCommand/dashboard"><img src="https://img.shields.io/codacy/grade/b30dee6110a44335b36a1cdf47f0566f/main?logo=codacy&label=Codacy" alt="Điểm chất lượng mã Codacy" /></a>
    <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white" alt="Windows 10 và 11" />
    <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11" />
    <img src="https://img.shields.io/badge/Local%20LLM-Ollama-black" alt="Hỗ trợ LLM cục bộ Ollama" />
    <img src="https://img.shields.io/badge/Protocol-MCP-7C3AED" alt="Hỗ trợ Model Context Protocol" />
    <img src="https://img.shields.io/badge/Languages-KO%20%7C%20EN%20%7C%20JA%20%7C%20VI-orange" alt="Tiếng Hàn, Anh, Nhật, Việt" />
    <img src="https://img.shields.io/badge/License-MIT-green" alt="Giấy phép MIT" />
  </p>
  <p><a href="./README.md">English</a> · <a href="./README.ko.md">한국어</a> · <a href="./README.ja.md">日本語</a> · <strong>Tiếng Việt</strong></p>
  <p>
    <a href="https://github.com/DO0OG/Ari-VoiceCommand/releases/latest"><img src="https://img.shields.io/badge/Tải_về-Bản_phát_hành_mới_nhất-blue?style=for-the-badge" alt="Tải bản phát hành Ari mới nhất" /></a>
    <a href="https://ari-voice-command.vercel.app"><img src="https://img.shields.io/badge/Truy_cập-Trang_chủ-6c5ce7?style=for-the-badge" alt="Truy cập trang chủ Ari" /></a>
    <a href="./docs/USAGE.md"><img src="https://img.shields.io/badge/Đọc-Hướng_dẫn_sử_dụng-20a779?style=for-the-badge" alt="Đọc hướng dẫn sử dụng" /></a>
  </p>
</div>

---

Ari là một **trợ lý giọng nói AI mã nguồn mở cho Windows**. Gọi Ari bằng từ đánh thức, phím tắt, hoặc nhấp vào nhân vật trên màn hình, Ari sẽ lắng nghe, trả lời bằng giọng nói và thực hiện công việc trên PC của bạn. Các lệnh đơn giản được xử lý cục bộ ngay lập tức. Những tác vụ lớn hơn sẽ được lập kế hoạch, thực hiện bằng công cụ và kiểm tra từng bước.

> [!NOTE]
> Ari chỉ chạy trên **Windows 10/11 (64-bit)**.

## Ari có thể làm gì

| Lĩnh vực | Mô tả |
| :--- | :--- |
| **Hội thoại bằng giọng nói** | Bắt đầu trò chuyện bằng từ đánh thức, phím tắt hoặc nhấp vào nhân vật. Câu trả lời được đọc từng câu, và bạn có thể ngắt lời bất cứ lúc nào. |
| **Điều khiển PC** | Xử lý các lệnh như âm lượng, chụp màn hình, mở ứng dụng, cũng như các tác vụ máy tính nhiều bước. |
| **Phản hồi nhanh** | Các lệnh thường dùng được nhận diện và chạy trực tiếp trên PC mà không cần chờ LLM. |
| **Lựa chọn mô hình** | Dùng mô hình Ollama cục bộ, nhà cung cấp dịch vụ, hoặc bất kỳ máy chủ tương thích OpenAI nào. |
| **Công cụ giọng nói** | Nhận dạng giọng nói bằng Google hoặc Whisper ngoại tuyến. Tổng hợp giọng nói bằng Edge, CosyVoice3 cục bộ, OpenAI, ElevenLabs, Fish Audio và hơn thế nữa. |
| **Bộ nhớ** | Ghi nhớ những gì học được trong hội thoại và nhắc lại khi cần. Bạn có thể tự quản lý bằng "hãy nhớ" và "hãy quên". |
| **Mở rộng** | Thêm tính năng bằng plugin, kỹ năng `SKILL.md` và máy chủ MCP. |
| **Lệnh từ xa** | Gửi lệnh từ các tài khoản Telegram được phép. Mặc định tắt. |
| **Nhân vật** | Nhân vật trên màn hình thể hiện trạng thái, cảm xúc của Ari và chủ động lên tiếng khi có sự kiện. |
| **Cảnh báo chủ động** | Cảnh báo trước khi pin xuống dưới 20% lúc không cắm sạc hoặc ổ hệ thống còn dưới 10 GB (mặc định bật). Bật tóm tắt buổi sáng để Ari báo các tác vụ đã lên lịch còn lại trong ngày vào giờ bạn đặt, có thể kèm sự kiện Google Calendar và thời tiết (tóm tắt buổi sáng và hai mục bổ sung đều mặc định tắt). |
| **Xác nhận trước hành động rủi ro** | Tắt máy, khởi động lại, gửi Gmail và ghi đè tệp hiện có sẽ yêu cầu xác nhận trước. Trong chat văn bản, bật nút `📋` trong cửa sổ chat để xem kế hoạch của tác vụ nhiều bước và phê duyệt trước khi chạy (mặc định tắt). |
| **Tên gọi và giọng điệu** | Đặt tên Ari dùng để gọi bạn và giọng điệu trả lời trong Cài đặt RP. Để trống nếu không muốn thêm gì. |
| **Ngôn ngữ** | Tiếng Hàn, Tiếng Anh, Tiếng Nhật, Tiếng Việt |

## Thử nói những câu này

```text
"Mấy giờ rồi?"
"Đặt âm lượng 30%."
"Chụp màn hình giúp tôi."
"Những ứng dụng nào đang chạy?"
"Hãy nhớ rằng tôi thích câu trả lời ngắn gọn."
"Quên sở thích tôi vừa nói đi."
```

Với những yêu cầu phức tạp hơn, agent sẽ lập kế hoạch và xử lý từng bước. Những gì Ari thực sự có thể làm phụ thuộc vào các tính năng bạn bật và mô hình bạn chọn.

## Cài đặt

### Yêu cầu

- Windows 10/11 (64-bit)
- Khuyến nghị RAM 8 GB
- Khuyến nghị VRAM 4 GB nếu chạy mô hình cục bộ bằng GPU
- Python 3.11 nếu chạy từ mã nguồn

### Bộ cài đặt

Tải `Ari-Setup-<version>.exe` từ **[GitHub Releases](https://github.com/DO0OG/Ari-VoiceCommand/releases/latest)** và chạy. Ari mặc định cài vào `Program Files\Ari` và lưu cài đặt, lịch sử trong `%AppData%\Ari`. Để xác minh tệp đã tải, xem [Xác minh bản phát hành và lưu ý về antivirus](./docs/SECURITY.md). Tình trạng ký mã: [Chính sách ký mã](./docs/CODE_SIGNING.md).

### Chạy từ mã nguồn

```bat
git clone https://github.com/DO0OG/Ari-VoiceCommand.git
cd Ari-VoiceCommand\VoiceCommand
setup.bat
Ari.vbs
```

Dùng `setup.bat --with-tts` để cài thêm CosyVoice3 cục bộ. Nếu Ari không khởi động, chạy `Ari.bat` để xem lỗi.

## Quyền riêng tư và chạy cục bộ

Nếu dùng Ollama cho LLM, Whisper cho nhận dạng giọng nói, CosyVoice3 cho tổng hợp giọng nói và embedding cục bộ cho tìm kiếm bộ nhớ, toàn bộ xử lý đó sẽ ở lại trên PC của bạn. Nếu tổng hợp giọng nói cục bộ khởi tạo thất bại, hoặc lỗi khi tổng hợp câu trước khi phát ra âm thanh, cài đặt mặc định sẽ chuyển sang Edge TTS, dịch vụ này gửi văn bản đến Microsoft; đặt `tts_fallback_provider` thành `none` để ngăn việc này. Dữ liệu nào rời khỏi PC phụ thuộc vào nhà cung cấp và tính năng bạn bật.

- Embedding từ xa và tích hợp Telegram mặc định tắt.
- Chỉ các plugin bạn phê duyệt mới được tải. Plugin đã phê duyệt chạy với quyền của ứng dụng và không bị cô lập, nên chỉ phê duyệt những plugin bạn tin tưởng.

## Tài liệu

Các tài liệu dưới đây được viết bằng tiếng Hàn.

- **[Hướng dẫn sử dụng](./docs/USAGE.md)** — cài đặt, nhà cung cấp và công cụ giọng nói, kỹ năng, ví dụ tự động hóa
- **[Mục lục tài liệu](./docs/README.md)** — tất cả tài liệu, sơ đồ kiến trúc, kết quả đánh giá quyết định cục bộ
- **[Ghi chú phát hành](https://github.com/DO0OG/Ari-VoiceCommand/releases)** — thay đổi theo từng phiên bản
- Dành cho nhà phát triển: [Plugin](./docs/PLUGIN_GUIDE.md) · [Máy chủ và công cụ MCP](./docs/MCP_SERVER.md) · [Agent tự chủ](./docs/AGENT_ADVANCED.md) · [Bộ quyết định cục bộ](./docs/LOCAL_DECISION_ENGINE.md) · [Giao diện](./docs/THEME_CUSTOMIZATION.md) · [Thông tin xác thực](./docs/CREDENTIALS.md) · [Hướng dẫn đóng góp](./docs/CONTRIBUTING.md)

Đóng góp luôn được chào đón.

## Tài nguyên & ghi công

- Hình minh họa nhân vật mặc định bởi **JAraTang**: <https://www.pixiv.net/users/78194943>
- Phông chữ bong bóng thoại `Galmuri14` bởi Lee Minseo (quiple), cấp phép theo SIL Open Font License 1.1: <https://github.com/quiple/galmuri>

Nội dung giấy phép nằm trong `VoiceCommand/Galmuri-OFL.txt`; hãy kèm theo khi phân phối lại tệp phông chữ.

## Giấy phép

Copyright © 2026 [DO0OG (MAD_DOGGO)](https://github.com/DO0OG).

Ari được phát hành theo **Giấy phép MIT**.
