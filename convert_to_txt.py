"""
将 labor_law 和 labor_cases 文件夹中的所有 .doc/.docx 文件转换为 .txt 文件
支持真正的 .docx 和旧版 .doc 格式
"""

import os
import sys
import zipfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def is_real_docx(filepath):
    """检查文件是否是真正的 docx（ZIP 格式），还是旧版 doc 伪装"""
    try:
        with zipfile.ZipFile(filepath, 'r') as zf:
            return 'word/document.xml' in zf.namelist()
    except (zipfile.BadZipFile, Exception):
        return False


def convert_with_python_docx(filepath):
    """用 python-docx 读取真正的 .docx 文件"""
    from docx import Document
    doc = Document(filepath)
    all_text = []
    for para in doc.paragraphs:
        if para.text.strip():
            all_text.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_text:
                all_text.append(" | ".join(row_text))
    return "\n".join(all_text)


def convert_with_win32com(filepath):
    """用 Windows Word COM 对象转换（需要安装 MS Word）"""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    try:
        doc = word.Documents.Open(filepath)
        text = doc.Content.Text
        doc.Close()
        return text
    finally:
        word.Quit()
        pythoncom.CoUninitialize()


def convert_with_olefile(filepath):
    """用 olefile 从旧版 .doc 中提取文本"""
    import olefile
    ole = olefile.OleFileIO(filepath)
    # .doc 文件的文本存在 WordDocument 流中
    if ole.exists('WordDocument'):
        stream = ole.openstream('WordDocument')
        data = stream.read()
        # 尝试用多种编码解码
        for encoding in ['utf-16-le', 'gbk', 'gb2312', 'utf-8', 'latin-1']:
            try:
                text = data.decode(encoding, errors='ignore')
                # 过滤掉太多乱码的结果
                clean_lines = [line.strip() for line in text.split('\n')
                               if any('\u4e00' <= c <= '\u9fff' for c in line)]
                if clean_lines:
                    return "\n".join(clean_lines)
            except Exception:
                continue
    return None


def convert_file(src_path, dst_path):
    """将单个文档转换为 txt，自动选择合适的方法"""
    basename = os.path.basename(src_path)

    # 方法1: 真正的 .docx -> python-docx
    if is_real_docx(src_path):
        try:
            text = convert_with_python_docx(src_path)
            if text.strip():
                with open(dst_path, 'w', encoding='utf-8') as f:
                    f.write(text)
                print(f"  [python-docx] OK: {basename}")
                return True
        except Exception as e:
            print(f"  [python-docx] 失败: {basename} - {e}")

    # 方法2: 旧版 .doc -> 尝试 MS Word COM（Windows 专用）
    try:
        import pythoncom
        import win32com.client
        try:
            text = convert_with_win32com(src_path)
            if text and text.strip():
                with open(dst_path, 'w', encoding='utf-8') as f:
                    f.write(text)
                print(f"  [win32com] OK: {basename}")
                return True
        except Exception as e:
            print(f"  [win32com] 失败: {basename} - {e}")
    except ImportError:
        print(f"  [提示] 未安装 pywin32，可运行: pip install pywin32")

    # 方法3: olefile 兜底提取文本
    try:
        text = convert_with_olefile(src_path)
        if text and text.strip():
            with open(dst_path, 'w', encoding='utf-8') as f:
                f.write(text)
            print(f"  [olefile] OK: {basename}")
            return True
    except ImportError:
        print(f"  [提示] 未安装 olefile，可运行: pip install olefile")
    except Exception as e:
        print(f"  [olefile] 失败: {basename} - {e}")

    print(f"  [全部失败] {basename}")
    return False


def process_folder(src_folder, dst_folder=None):
    """处理文件夹中所有 .doc/.docx 文件"""
    if dst_folder is None:
        dst_folder = src_folder + "_txt"
    os.makedirs(dst_folder, exist_ok=True)

    supported = [".docx", ".doc"]
    files = [f for f in os.listdir(src_folder)
             if os.path.splitext(f)[1].lower() in supported]

    if not files:
        print(f"  文件夹 {src_folder} 中未找到 .doc/.docx 文件")
        return

    success = 0
    fail = 0
    for f in sorted(files):
        src_path = os.path.join(src_folder, f)
        txt_name = os.path.splitext(f)[0] + ".txt"
        dst_path = os.path.join(dst_folder, txt_name)
        if convert_file(src_path, dst_path):
            success += 1
        else:
            fail += 1

    print(f"  完成: {success} 成功, {fail} 失败")


if __name__ == "__main__":
    print("=" * 60)
    print("开始转换劳动法数据文件...")
    print("=" * 60)

    # 转换法条文件
    law_src = os.path.join(BASE_DIR, "labor_law")
    law_dst = os.path.join(BASE_DIR, "labor_law_txt")
    print(f"\n[1] 转换法条: {law_src} -> {law_dst}")
    process_folder(law_src, law_dst)

    # 转换案例文件
    case_src = os.path.join(BASE_DIR, "labor_cases")
    case_dst = os.path.join(BASE_DIR, "labor_cases_txt")
    print(f"\n[2] 转换案例: {case_src} -> {case_dst}")
    process_folder(case_src, case_dst)

    print("\n" + "=" * 60)
    print("转换完成！")
    print("=" * 60)
