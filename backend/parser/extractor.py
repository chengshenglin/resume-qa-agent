import io
import json
import re
from typing import Dict, Any

from PyPDF2 import PdfReader
import docx

from core.llm_factory import build_llm
from langchain_core.messages import HumanMessage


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
        elif ext in ['doc', 'docx']:
            doc = docx.Document(io.BytesIO(file_bytes))
            for para in doc.paragraphs:
                if para.text:
                    text += para.text + "\n"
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
            "summary": "未能提取到有效信息"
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
                "summary": parsed.get("summary", "")
            }
            
    except Exception as e:
        print(f"LLM Extraction Error: {e}")
        
    # Fallback if LLM fails
    return {
        "raw_text": raw_text,
        "skills": ["提取失败"],
        "summary": "结构化提取失败，仅保留原始文本。"
    }
