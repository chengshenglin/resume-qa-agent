import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Dict, Any

from PyPDF2 import PdfReader
import docx

from core.llm_factory import build_llm
from langchain_core.messages import HumanMessage


def _normalize_text_lines(lines: list[str]) -> str:
    cleaned: list[str] = []
    seen = set()
    for line in lines:
        text = line.strip()
        if not text:
            continue
        if text in seen:
            continue
        seen.add(text)
        cleaned.append(text)
    return "\n".join(cleaned).strip()


def _extract_docx_text(doc_bytes: bytes) -> str:
    """Extract text from docx paragraphs/tables/headers/footers with XML fallback."""
    lines: list[str] = []

    # Primary extraction via python-docx object model.
    doc = docx.Document(io.BytesIO(doc_bytes))
    for para in doc.paragraphs:
        if para.text and para.text.strip():
            lines.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell_text = (cell.text or "").strip()
                if cell_text:
                    lines.append(cell_text)
    for section in doc.sections:
        for para in section.header.paragraphs:
            if para.text and para.text.strip():
                lines.append(para.text)
        for para in section.footer.paragraphs:
            if para.text and para.text.strip():
                lines.append(para.text)

    text = _normalize_text_lines(lines)
    if text:
        return text

    # Fallback extraction from raw XML (handles some non-standard docx structures).
    xml_lines: list[str] = []
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(doc_bytes), "r") as zf:
        xml_targets = [name for name in zf.namelist() if name.startswith("word/") and name.endswith(".xml")]
        for name in xml_targets:
            try:
                xml_data = zf.read(name)
                root = ET.fromstring(xml_data)
                for t in root.findall(".//w:t", ns):
                    if t.text and t.text.strip():
                        xml_lines.append(t.text)
            except Exception:
                continue
    return _normalize_text_lines(xml_lines)


def extract_text_from_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract raw text from various file formats."""
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    text = ""
    
    try:
        if ext == 'pdf':
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        elif ext == 'docx':
            text = _extract_docx_text(file_bytes)
        elif ext == 'doc':
            text = "[暂不支持 .doc 二进制格式，请另存为 .docx 后重试。]"
        elif ext in ['png', 'jpg', 'jpeg']:
            text = "[暂不支持图片 OCR，请上传 PDF 或 Word 格式简历。]"
        else:
            # Fallback to plain text
            text = file_bytes.decode('utf-8', errors='ignore')
    except Exception as e:
        text = f"[文本提取失败: {str(e)}]"
        
    return text.strip()


def parse_resume(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Parse resume and extract structured skills and summary using LLM."""
    raw_text = extract_text_from_bytes(file_bytes, filename)
    
    if not raw_text or "文本提取失败" in raw_text or "暂不支持图片" in raw_text:
        return {
            "raw_text": raw_text or "空文件",
            "skills": [],
            "summary": "未能提取到有效信息",
            "parse_ok": False,
            "error": "文档文本提取失败，请检查文件是否损坏或格式不受支持。",
        }
    
    try:
        # Use Chat model for extraction
        llm = build_llm("question", temperature=0.1) 
        
        prompt = f"""
请作为专业 HR，从以下简历文本中提取关键信息。

简历文本：
{raw_text[:3000]} 

请严格按照以下 JSON 格式输出结果，不要输出任何多余的解释文字、代码块符号(如 ```json )：
{{
    "skills": ["技术栈1", "技术栈2"],
    "summary": "候选人的核心经历一句话摘要（50字以内）"
}}
"""
        response = llm.invoke([HumanMessage(content=prompt)])
        content = response.content
        
        # Clean up potential markdown code block wrappers
        content = content.replace("```json", "").replace("```", "").strip()
        
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group(0))
            return {
                "raw_text": raw_text,
                "skills": parsed.get("skills", []),
                "summary": parsed.get("summary", ""),
                "parse_ok": True,
                "error": "",
            }
            
    except Exception as e:
        print(f"LLM Extraction Error: {e}")
        
    # Fallback if LLM fails
    return {
        "raw_text": raw_text,
        "skills": [],
        "summary": "结构化提取失败，仅保留原始文本。",
        "parse_ok": False,
        "error": "LLM 结构化提取失败，请稍后重试。",
    }
