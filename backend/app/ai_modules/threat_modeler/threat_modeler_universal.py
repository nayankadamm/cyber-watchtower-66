#!/usr/bin/env python3
"""
Enhanced Threat Modeler that supports both Ollama and LMStudio APIs
Test with: python threat_modeler_lmstudio.py -f test_architecture.md --model openai/gpt-oss-20b --lmstudio
"""

import argparse
import json
import sys
import os
import re
import subprocess
import requests
from datetime import datetime
from typing import Dict, List, Optional, Any

# Import architecture validator
HAS_VALIDATOR = False
try:
    from .architecture_validator import ArchitectureValidator
    HAS_VALIDATOR = True
except ImportError:
    try:
        from architecture_validator import ArchitectureValidator
        HAS_VALIDATOR = True
    except ImportError:
        print("⚠️  Architecture validator not available", file=sys.stderr)
        ArchitectureValidator = None

# Import diagram converter
HAS_DIAGRAM_CONVERTER = False
try:
    from .diagram_parser import DiagramConverter
    HAS_DIAGRAM_CONVERTER = True
except ImportError:
    try:
        from diagram_parser import DiagramConverter
        HAS_DIAGRAM_CONVERTER = True
    except ImportError:
        print("⚠️  Diagram parser not available", file=sys.stderr)
        DiagramConverter = None


class UniversalThreatModeler:
    def __init__(self, model: str = "llama3.2:1b", use_lmstudio: bool = False, 
                 ollama_url: str = "http://localhost:11434", 
                 lmstudio_url: str = "http://localhost:1234"):
        self.model = model
        self.use_lmstudio = use_lmstudio
        self.ollama_url = ollama_url
        self.lmstudio_url = lmstudio_url
        self.stride_categories = {
            "S": "Spoofing",
            "T": "Tampering", 
            "R": "Repudiation",
            "I": "Information Disclosure",
            "D": "Denial of Service",
            "E": "Elevation of Privilege"
        }
        self.domains = {
            "finance": "Financial Services",
            "healthcare": "Healthcare & Medical",
            "ecommerce": "E-Commerce & Retail",
            "government": "Government & Public Sector",
            "education": "Education",
            "manufacturing": "Manufacturing & Industrial",
            "technology": "Technology & SaaS",
            "energy": "Energy & Utilities",
            "general": "General Purpose",
            "automotive": "Automotive & Mobility",
            "embedded": "Embedded Systems",
            "iot": "IoT & Edge",
            "robotics": "Robotics & Automation",
            "aerospace": "Aerospace & Avionics"
        }
        self.compliance_frameworks = {
            "gdpr": "GDPR (General Data Protection Regulation)",
            "hipaa": "HIPAA (Health Insurance Portability and Accountability Act)",
            "pci-dss": "PCI-DSS (Payment Card Industry Data Security Standard)",
            "sox": "SOX (Sarbanes-Oxley Act)",
            "iso27001": "ISO 27001 (Information Security Management)",
            "nist": "NIST Cybersecurity Framework",
            "fedramp": "FedRAMP (Federal Risk and Authorization Management Program)",
            "ccpa": "CCPA (California Consumer Privacy Act)",
            "fisma": "FISMA (Federal Information Security Management Act)",
            "soc2": "SOC 2 (Service Organization Control 2)",
            "iso21434": "ISO 21434 (Road vehicles — cybersecurity engineering)",
            "iso26262": "ISO 26262 (Road vehicles — functional safety)",
            "unr155": "UN R155 (UNECE vehicle cybersecurity regulation)",
            "iec62443": "IEC 62443 (Industrial automation and control systems security)",
            "iso22301": "ISO 22301 (Business continuity management)",
            "none": "No specific compliance requirements"
        }
        
        # Initialize diagram converter if available
        self.diagram_converter = (
            DiagramConverter() if HAS_DIAGRAM_CONVERTER and DiagramConverter is not None else None
        )
    
    def check_connection(self) -> bool:
        """Check if the selected AI service is running"""
        try:
            if self.use_lmstudio:
                response = requests.get(f"{self.lmstudio_url}/v1/models", timeout=5)
                return response.status_code == 200
            else:
                response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
                return response.status_code == 200
        except requests.RequestException:
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        try:
            if self.use_lmstudio:
                response = requests.get(f"{self.lmstudio_url}/v1/models", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    return [model["id"] for model in data.get("data", [])]
            else:
                response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    return [model["name"] for model in data.get("models", [])]
            return []
        except requests.RequestException:
            return []

    def generate_analysis(self, prompt: str) -> Dict:
        """Generate threat analysis using either Ollama or LMStudio"""
        try:
            if self.use_lmstudio:
                # Use OpenAI-compatible API for LMStudio
                response = requests.post(
                    f"{self.lmstudio_url}/v1/chat/completions",
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "max_tokens": 4000,
                        "temperature": 0.7
                    },
                    timeout=300
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    return {"success": True, "response": content}
                else:
                    return {"success": False, "error": f"LMStudio API failed: {response.status_code}"}
                    
            else:
                # Use Ollama API
                response = requests.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False
                    },
                    timeout=300
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return {"success": True, "response": result.get("response", "")}
                else:
                    return {"success": False, "error": f"Ollama API failed: {response.status_code}"}
                    
        except requests.RequestException as e:
            return {"success": False, "error": f"Request failed: {str(e)}"}

    def create_stride_prompt(self, architecture_content: str, focus_areas: Optional[List[str]] = None, 
                            domain: Optional[str] = None, compliance: Optional[List[str]] = None) -> str:
        """Create STRIDE-based threat modeling prompt"""
        focus_filter = ""
        if focus_areas:
            focus_filter = f"\nFocus particularly on these STRIDE categories: {', '.join([f'{cat} ({self.stride_categories[cat]})' for cat in focus_areas])}\n"

        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain Context:** This system operates in the {self.domains[domain]} domain. Consider domain-specific threats, security best practices, and common attack vectors relevant to {self.domains[domain]}.\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [f"{self.compliance_frameworks.get(c, c)}" for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance & Regulatory Requirements:** This system must comply with: {', '.join(frameworks)}. Identify threats related to compliance violations, data protection requirements, audit controls, and regulatory penalties.\n"

        prompt = f"""
You are an expert cybersecurity architect and threat modeling specialist. Analyze the following system architecture and create a comprehensive threat model using the STRIDE methodology.

{focus_filter}{domain_context}{compliance_context}

Please provide your analysis in this structured format:

## 🏗️ ARCHITECTURE OVERVIEW
Brief summary of the system architecture and key components

## 🛡️ STRIDE THREAT ANALYSIS

### 🎭 SPOOFING THREATS
- Threat scenarios where attackers impersonate users/systems
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 🔧 TAMPERING THREATS  
- Threat scenarios involving unauthorized data/system modification
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 📝 REPUDIATION THREATS
- Threat scenarios where users deny performing actions
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 📊 INFORMATION DISCLOSURE THREATS
- Threat scenarios involving unauthorized access to sensitive data
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 🚫 DENIAL OF SERVICE THREATS
- Threat scenarios that could make systems unavailable
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 👑 ELEVATION OF PRIVILEGE THREATS
- Threat scenarios where attackers gain unauthorized higher privileges
- Affected components and attack vectors
- Risk level (High/Medium/Low)

## 🎯 TOP PRIORITY THREATS
List the 5 most critical threats ranked by risk

## 🛠️ MITIGATION STRATEGIES
Specific security controls for high-priority threats, please be specific to the exact places in the architecture.

## 📋 SECURITY REQUIREMENTS
Recommended security requirements to implement, please be specific to the exact places in the architecture.

## ⚖️ COMPLIANCE & REGULATORY CONSIDERATIONS
{f"Specific threats and controls related to {compliance_context.split(': ')[1] if compliance_context else 'N/A'}" if compliance_context else ""}
- Data protection and privacy requirements
- Audit and logging requirements
- Access control and authentication requirements
- Encryption and data handling requirements
- Incident response and breach notification requirements

Architecture to analyze:
{architecture_content}

Don't give generic advice, guidelines, or best practices.
Please be thorough and specific based on the actual architecture provided.
"""
        return prompt

    def analyze_threats(self, architecture_content: str, focus_areas: Optional[List[str]] = None,
                       domain: Optional[str] = None, compliance: Optional[List[str]] = None) -> Dict:
        """Analyze architecture for threats"""
        if not self.check_connection():
            service_name = "LMStudio" if self.use_lmstudio else "Ollama"
            return {"error": f"Cannot connect to {service_name}. Make sure it's running."}

        # Check if model is available
        available_models = self.get_available_models()
        if available_models and self.model not in available_models:
            return {"error": f"Model {self.model} not available. Available models: {', '.join(available_models[:5])}"}

        prompt = self.create_stride_prompt(architecture_content, focus_areas, domain, compliance)
        result = self.generate_analysis(prompt)
        
        if result["success"]:
            return {
                "success": True,
                "threat_model": result["response"],
                "timestamp": datetime.now().isoformat(),
                "model_used": self.model,
                "service_used": "LMStudio" if self.use_lmstudio else "Ollama",
                "stride_focus": focus_areas or "All categories",
                "domain": self.domains.get(domain, "General") if domain else "General",
                "compliance": [self.compliance_frameworks.get(c, c) for c in compliance] if compliance else []
            }
        else:
            return {"error": result["error"]}

    def generate_threat_matrix(self, architecture_content: str) -> Dict:
        """Generate threat matrix"""
        matrix_prompt = f"""Analyze this architecture and create a threat matrix showing STRIDE categories vs components.

Architecture:
{architecture_content[:2000]}

For each major component, identify which STRIDE categories apply and assign risk levels.

Format your response as:
Component: [Name], Threats: [S,T,R,I,D,E letters], Risk: [High/Medium/Low]

Example:
Component: API Gateway, Threats: S,T,I,D,E, Risk: High
Component: Database, Threats: T,I,D, Risk: High
Component: User Service, Threats: S,T,R,I,E, Risk: Medium

Use only STRIDE letters: S, T, R, I, D, E
Risk levels: High, Medium, Low"""

        result = self.generate_analysis(matrix_prompt)
        
        if not result["success"]:
            return {"success": False, "error": result["error"]}

        # Parse the response to extract components
        components = []
        lines = result["response"].split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Handle markdown table format: | Component | Threats | Risk |
            if line.startswith('|') and '|' in line and not line.startswith('|---'):
                parts = [p.strip() for p in line.split('|')]
                if len(parts) >= 4:  # Should have empty, component, threats, risk
                    try:
                        name_part = parts[1].strip()
                        threats_part = parts[2].strip() if len(parts) > 2 else ""
                        risk_part = parts[3].strip() if len(parts) > 3 else ""
                        
                        # Clean up component name (remove markdown formatting)
                        name_part = re.sub(r'\*\*([^*]+)\*\*', r'\1', name_part)  # Remove **bold**
                        
                        # Extract STRIDE letters from threats part
                        threat_letters = []
                        for char in ['S', 'T', 'R', 'I', 'D', 'E']:
                            if char in threats_part:
                                threat_letters.append(char)
                        
                        # Extract risk level
                        risk_level = "Unknown"
                        if 'High' in risk_part:
                            risk_level = "High"
                        elif 'Medium' in risk_part:
                            risk_level = "Medium"
                        elif 'Low' in risk_part:
                            risk_level = "Low"
                        elif 'Very High' in risk_part:
                            risk_level = "Very High"
                        
                        if name_part and name_part.lower() not in ['component', 'threats', 'risk']:
                            components.append({
                                "name": name_part,
                                "threats": threat_letters if threat_letters else ['S', 'T', 'I'],
                                "risk_level": risk_level
                            })
                    except (IndexError, ValueError):
                        continue
            
            # Handle simple format: Component: Name, Threats: S,T,I, Risk: High
            elif 'Component:' in line and 'Threats:' in line and 'Risk:' in line:
                try:
                    name_part = line.split('Component:')[1].split(',')[0].strip()
                    threats_part = line.split('Threats:')[1].split(',')[0]
                    threat_letters = [t.strip() for t in threats_part.replace(',', '').split() 
                                    if t.strip() in ['S', 'T', 'R', 'I', 'D', 'E']]
                    risk_part = line.split('Risk:')[1].strip()
                    risk_level = risk_part.split()[0] if risk_part.split() else "Unknown"
                    
                    if name_part and threat_letters:
                        components.append({
                            "name": name_part,
                            "threats": threat_letters,
                            "risk_level": risk_level
                        })
                except (IndexError, ValueError):
                    continue
        
        return {
            "success": True, 
            "matrix": {"components": components},
            "raw_text": result["response"]
        }

    def format_threat_matrix(self, matrix_result: Dict, format_type: str = "text") -> str:
        """Format threat matrix as a table"""
        if not matrix_result.get("success"):
            return f"❌ Error generating threat matrix: {matrix_result.get('error', 'Unknown error')}"

        matrix = matrix_result.get("matrix", {})
        components = matrix.get("components", [])
        
        if not components:
            return "No components found in threat matrix"

        output = []
        
        if format_type == "markdown":
            output.append("## 📊 THREAT MATRIX (STRIDE vs Components)")
            output.append("")
            output.append("| Component | S | T | R | I | D | E | Risk |")
            output.append("|-----------|---|---|---|---|---|---|------|")
            
            for comp in components:
                name = comp.get("name", "Unknown")
                threats = comp.get("threats", [])
                risk = comp.get("risk_level", "Unknown")
                
                row = f"| {name} |"
                for category in ["S", "T", "R", "I", "D", "E"]:
                    row += f" {'✓' if category in threats else '·'} |"
                row += f" {risk} |"
                output.append(row)
            
            output.append("")
            output.append("**Legend:** S=Spoofing, T=Tampering, R=Repudiation, I=Info Disclosure, D=DoS, E=Elevation")
        else:
            output.append("📊 THREAT MATRIX (STRIDE vs Components)")
            output.append("=" * 60)
            output.append(f"{'Component':<25} {'S':<3} {'T':<3} {'R':<3} {'I':<3} {'D':<3} {'E':<3} {'Risk':<8}")
            output.append("-" * 60)
            
            for comp in components:
                name = comp.get("name", "Unknown")[:24]
                threats = comp.get("threats", [])
                risk = comp.get("risk_level", "Unknown")
                
                row = f"{name:<25}"
                for category in ["S", "T", "R", "I", "D", "E"]:
                    row += f"{'✓' if category in threats else '·':<3}"
                row += f"{risk:<8}"
                output.append(row)
            
            output.append("")
            output.append("Legend: S=Spoofing, T=Tampering, R=Repudiation, I=Info Disclosure, D=DoS, E=Elevation")
        
        return "\n".join(output)
        
    def generate_sdl_diagram(self, architecture_content: str) -> Dict:
        """Generate an SDL-style architecture diagram in Mermaid format"""
        diagram_prompt = f"""
Analyze this architecture and create an SDL (Security Development Lifecycle) style diagram in Mermaid format.
Show trust boundaries, data flows, and security controls.

Architecture:
{architecture_content[:3000]}

Create a Mermaid diagram that shows:
1. Trust boundaries (different colors/groupings)
2. Data flows with security annotations
3. External entities vs internal components
4. Critical security controls

Respond with valid Mermaid syntax only. Use this format:

```mermaid
graph TD
    subgraph "Internet Boundary"
        User[User/Attacker]
        CDN[CDN]
    end
    
    subgraph "DMZ"
        LB[Load Balancer]
        WAF[Web App Firewall]
    end
    
    subgraph "Internal Network"
        API[API Gateway]
        Auth[Auth Service]
    end
    
    subgraph "Data Tier"
        DB[(Database)]
        Cache[(Cache)]
    end
    
    User -->|HTTPS| CDN
    CDN -->|HTTPS| LB
    LB -->|HTTPS| WAF
    WAF -->|Filtered Traffic| API
    API -->|JWT Auth| Auth
    API -->|Encrypted| DB
    
    classDef external fill:#ffcccc
    classDef dmz fill:#ffffcc
    classDef internal fill:#ccffcc
    classDef data fill:#ccccff
    
    class User,CDN external
    class LB,WAF dmz
    class API,Auth internal
    class DB,Cache data
```
Make sure to surround all the elements with double quotes so that special characters don't give syntax error.
Don't use space in multiword elements, instead make them one word in camel case.
Only return the mermaid code block, nothing else.
"""

        result = self.generate_analysis(diagram_prompt)
        
        if not result["success"]:
            return {"success": False, "error": result["error"]}

        diagram_text = result["response"]
        
        # Extract mermaid code block
        mermaid_match = re.search(r'```mermaid\n(.*?)\n```', diagram_text, re.DOTALL)
        if mermaid_match:
            mermaid_code = mermaid_match.group(1)
            return {"success": True, "diagram": mermaid_code}
        else:
            # Try to find mermaid code without code blocks
            if "graph" in diagram_text or "flowchart" in diagram_text:
                return {"success": True, "diagram": diagram_text.strip()}
            else:
                return {"success": False, "error": "Could not extract valid Mermaid diagram"}

    def format_sdl_diagram(self, diagram_result: Dict) -> str:
        """Format SDL diagram for output"""
        if not diagram_result.get("success"):
            return f"❌ Error generating SDL diagram: {diagram_result.get('error', 'Unknown error')}"

        output = []
        output.append("## 🏗️ SECURITY ARCHITECTURE DIAGRAM")
        output.append("")
        output.append("```mermaid")
        output.append(diagram_result.get("diagram", ""))
        output.append("```")
        output.append("")
        output.append("**Trust Boundaries:**")
        output.append("- 🔴 External (Internet-facing)")
        output.append("- 🟡 DMZ (Demilitarized Zone)")  
        output.append("- 🟢 Internal (Protected Network)")
        output.append("- 🔵 Data Tier (Databases & Storage)")
        output.append("")
        
        return "\n".join(output)

    def load_architecture(self, file_path: str) -> str:
        """
        Load architecture from file, supporting multiple formats
        
        Args:
            file_path: Path to architecture file (.md, .txt, .vsdx, .drawio, .xml)
            
        Returns:
            Architecture content as string
        """
        # Check if diagram converter is available and it's a diagram file
        if self.diagram_converter and self.diagram_converter.is_diagram_file(file_path):
            print(f"🔄 Detected diagram file, converting to markdown...")
            architecture_content = self.diagram_converter.convert_to_markdown(file_path)
            print(f"✅ Diagram converted successfully")
            
            # Optionally save the converted markdown
            output_path = file_path.rsplit('.', 1)[0] + '_converted.md'
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(architecture_content)
            print(f"📄 Converted architecture saved to: {output_path}")
            
            return architecture_content
        else:
            # Regular text/markdown file
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
    
    def save_report_to_file(self, report_content: str, report_type: str = "threat_analysis") -> str:
        """
        Save report to reports directory with timestamp
        
        Args:
            report_content: The report content to save
            report_type: Type of report (threat_analysis, matrix, diagram, comprehensive)
            
        Returns:
            Path to saved report file
        """
        # Create reports directory if it doesn't exist
        script_dir = os.path.dirname(os.path.abspath(__file__))
        reports_dir = os.path.join(os.path.dirname(script_dir), 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{report_type}_{timestamp}.md"
        filepath = os.path.join(reports_dir, filename)
        
        # Save report
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        return filepath


def main():
    parser = argparse.ArgumentParser(description="Universal threat modeling tool (Ollama + LMStudio)")
    
    parser.add_argument('-f', '--file', help='Architecture file to analyze (.md, .txt, .vsdx, .drawio, .xml)')
    parser.add_argument('--stdin', action='store_true', help='Read from stdin')
    parser.add_argument('-o', '--output', help='Output file')
    parser.add_argument('--format', choices=['text', 'markdown', 'pdf'], default='text')
    parser.add_argument('--model', '-m', default='llama3.2:1b', help='Model to use')
    parser.add_argument('--ollama', action='store_true', help='Use Ollama server')
    parser.add_argument('--lmstudio', action='store_true', help='Use LMStudio server')
    parser.add_argument('--lmstudio-url', default='http://localhost:1234', help='LMStudio URL')
    parser.add_argument('--ollama-url', default='http://localhost:11434', help='Ollama URL')
    parser.add_argument('--stride', help='Focus STRIDE categories (e.g., S,T,I)')
    parser.add_argument('--domain', choices=['finance', 'healthcare', 'ecommerce', 'government', 'education', 'manufacturing', 'technology', 'energy', 'general', 'automotive', 'embedded', 'iot', 'robotics', 'aerospace'], help='Application domain for context-specific threats')
    parser.add_argument('--compliance', help='Compliance frameworks (comma-separated: gdpr,hipaa,pci-dss,sox,iso27001,nist,fedramp,ccpa,fisma,soc2,iso21434,unr155,iso26262)')
    parser.add_argument('--matrix', action='store_true', help='Generate threat matrix only')
    parser.add_argument('--diagram', action='store_true', help='Generate SDL architecture diagram only')
    parser.add_argument('--comprehensive', action='store_true', help='Generate full report (analysis + matrix + diagram)')
    parser.add_argument('--skip-validation', action='store_true', help='Skip architecture file validation')
    parser.add_argument('--force', action='store_true', help='Force analysis even if validation fails')
    parser.add_argument('--validate-only', action='store_true', help='Only validate architecture file, do not perform threat modeling')

    args = parser.parse_args()

    if not args.file and not args.stdin:
        parser.error("Must specify either --file or --stdin")

    # Handle server selection - require explicit choice
    if args.ollama and args.lmstudio:
        parser.error("Cannot specify both --ollama and --lmstudio")
    
    if not args.ollama and not args.lmstudio:
        parser.error("Must specify either --ollama or --lmstudio server")
    
    use_lmstudio = args.lmstudio

    # Read content
    try:
        if args.stdin:
            content = sys.stdin.read()
        else:
            with open(args.file, 'r') as f:
                content = f.read()
    except Exception as e:
        print(f"❌ Error reading input: {e}", file=sys.stderr)
        sys.exit(1)

    # Validate architecture if validator is available and validation not skipped
    skip_validation = args.skip_validation
    validate_only = args.validate_only
    
    if HAS_VALIDATOR and not skip_validation and not args.stdin:
        print("🔍 Validating architecture file...", file=sys.stderr)
        assert ArchitectureValidator is not None
        validator = ArchitectureValidator()
        validation_result = validator.validate(content)
        
        # Print validation report
        print(validator.generate_report(validation_result), file=sys.stderr)
        
        # If validate-only mode, exit after validation
        if validate_only:
            sys.exit(0 if validation_result.is_valid else 1)
        
        # Warn if score is low
        if validation_result.score < 60:
            print(f"\n⚠️  WARNING: Architecture completeness score is {validation_result.score}%", file=sys.stderr)
            print("   Consider adding more details for better threat analysis.\n", file=sys.stderr)
            
            if not args.force:
                response = input("Continue anyway? (y/N): ")
                if response.lower() != 'y':
                    print("❌ Validation failed. Use --force to override or improve the architecture file.", file=sys.stderr)
                    sys.exit(1)
    elif validate_only:
        print("❌ Validator not available. Install architecture_validator.py", file=sys.stderr)
        sys.exit(1)

    # Parse STRIDE focus
    focus_areas = None
    if args.stride:
        focus_areas = [cat.upper().strip() for cat in args.stride.split(',')]

    # Parse domain
    domain = args.domain
    
    # Parse compliance frameworks
    compliance = None
    if args.compliance:
        compliance = [c.strip().lower() for c in args.compliance.split(',')]

    # Initialize threat modeler
    modeler = UniversalThreatModeler(
        model=args.model,
        use_lmstudio=use_lmstudio,
        ollama_url=args.ollama_url,
        lmstudio_url=args.lmstudio_url
    )

    service_name = "LMStudio" if use_lmstudio else "Ollama"
    
    # Build context message
    context_parts = []
    if domain:
        context_parts.append(f"Domain: {modeler.domains.get(domain, domain)}")
    if compliance:
        frameworks = [str(modeler.compliance_frameworks.get(c, c)) for c in compliance if c and modeler.compliance_frameworks.get(c)]
        if frameworks:
            context_parts.append(f"Compliance: {', '.join(frameworks)}")
    
    context_msg = f" ({', '.join(context_parts)})" if context_parts else ""
    print(f"🛡️ Generating threat model using {service_name} with {args.model}{context_msg}...", file=sys.stderr)

    try:
        # Read architecture
        if args.file:
            try:
                architecture = modeler.load_architecture(args.file)
            except Exception as e:
                print(f"❌ Error loading architecture file: {e}")
                sys.exit(1)
        else:
            architecture = content
        
        if args.comprehensive:
            # Generate comprehensive report with matrix and diagram
            print("📊 Generating comprehensive threat analysis with matrix and diagram...", file=sys.stderr)
            
            # Generate full analysis
            result = modeler.analyze_threats(architecture, focus_areas, domain, compliance)
            
            if "error" in result:
                print(f"❌ Error: {result['error']}", file=sys.stderr)
                sys.exit(1)
            
            # Generate threat matrix
            matrix_result = modeler.generate_threat_matrix(architecture)
            matrix_output = modeler.format_threat_matrix(matrix_result, args.format)
            
            # Generate SDL diagram (skip if generation fails to avoid UI errors)
            diagram_result = modeler.generate_sdl_diagram(architecture)
            diagram_section = ""
            if diagram_result.get("success"):
                diagram_section = modeler.format_sdl_diagram(diagram_result)
            
            # Combine into comprehensive report
            if args.format == "markdown":
                output = f"""# Comprehensive Threat Analysis Report

## Architecture Overview
{architecture[:500]}{'...' if len(architecture) > 500 else ''}

## Threat Analysis
{result['threat_model']}

## Threat Matrix Analysis
{matrix_output}

## SDL Security Architecture Diagram
{diagram_section}

---
*Report generated by Universal Threat Modeler using {service_name}*
*Generated at: {result['timestamp']}*
"""
            else:
                output = f"""COMPREHENSIVE THREAT ANALYSIS REPORT
{'=' * 60}

ARCHITECTURE OVERVIEW:
{architecture[:500]}{'...' if len(architecture) > 500 else ''}

THREAT ANALYSIS:
{result['threat_model']}

THREAT MATRIX ANALYSIS:
{matrix_output}

SDL SECURITY ARCHITECTURE DIAGRAM:
{diagram_section}

---
Report generated by Universal Threat Modeler using {service_name}
Generated at: {result['timestamp']}
"""
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "comprehensive")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        elif args.matrix:
            # Generate matrix only
            print("📊 Generating threat matrix...", file=sys.stderr)
            matrix_result = modeler.generate_threat_matrix(architecture)
            output = modeler.format_threat_matrix(matrix_result, args.format)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "matrix")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        elif args.diagram:
            # Generate SDL diagram only
            print("🏗️ Generating SDL architecture diagram...", file=sys.stderr)
            diagram_result = modeler.generate_sdl_diagram(architecture)
            output = modeler.format_sdl_diagram(diagram_result)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "diagram")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        else:
            # Generate full analysis
            result = modeler.analyze_threats(architecture, focus_areas, domain, compliance)
            
            if "error" in result:
                output = f"❌ Error: {result['error']}"
            else:
                output = []
                if args.format == "markdown":
                    output.append("# 🛡️ AI THREAT MODEL ANALYSIS")
                    output.append("")
                    output.append(f"**📅 Generated:** {result['timestamp']}")
                    output.append(f"**🤖 Service:** {result['service_used']}")
                    output.append(f"**🎯 Model:** {result['model_used']}")
                    output.append(f"**📋 Focus:** {result['stride_focus']}")
                    output.append(f"**🏢 Domain:** {result.get('domain', 'General')}")
                    if result.get('compliance'):
                        output.append(f"**⚖️ Compliance:** {', '.join(result['compliance'])}")
                    output.append("")
                else:
                    output.append("🛡️ AI THREAT MODEL ANALYSIS")
                    output.append("=" * 50)
                    output.append(f"📅 Generated: {result['timestamp']}")
                    output.append(f"🤖 Service: {result['service_used']}")
                    output.append(f"🎯 Model: {result['model_used']}")
                    output.append(f"📋 Focus: {result['stride_focus']}")
                    output.append(f"🏢 Domain: {result.get('domain', 'General')}")
                    if result.get('compliance'):
                        output.append(f"⚖️ Compliance: {', '.join(result['compliance'])}")
                    output.append("")
                
                output.append(result['threat_model'])
                output = "\n".join(output)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "threat_analysis")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)

        # Output results
        if args.output:
            # Handle PDF export
            if args.format == "pdf" and args.output.endswith('.pdf'):
                # Convert markdown to PDF
                temp_md = args.output.replace('.pdf', '_temp.md')
                with open(temp_md, 'w') as f:
                    # Ensure output is in markdown format for PDF conversion
                    if isinstance(output, str):
                        f.write(output)
                    else:
                        f.write("\n".join(output))
                
                try:
                    # Try pandoc first
                    subprocess.run(['pandoc', temp_md, '-o', args.output], check=True)
                    print(f"✅ PDF report saved to {args.output}", file=sys.stderr)
                    # Clean up temp file
                    os.remove(temp_md)
                except (subprocess.CalledProcessError, FileNotFoundError):
                    try:
                        # Try markdown-pdf as fallback
                        subprocess.run(['markdown-pdf', temp_md, '-o', args.output], check=True)
                        print(f"✅ PDF report saved to {args.output}", file=sys.stderr)
                        os.remove(temp_md)
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        print(f"⚠️  PDF conversion failed. Markdown saved to {temp_md}", file=sys.stderr)
                        print(f"💡 Install pandoc or markdown-pdf for PDF export", file=sys.stderr)
            else:
                # Regular file output
                with open(args.output, 'w') as f:
                    if isinstance(output, str):
                        f.write(output)
                    else:
                        f.write("\n".join(output))
                print(f"✅ Report saved to {args.output}", file=sys.stderr)
        else:
            if isinstance(output, str):
                print(output)
            else:
                print("\n".join(output))

    except Exception as e:
        print(f"❌ Error during analysis: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
