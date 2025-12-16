#!/usr/bin/env python3
"""
Architecture File Validator for Threat Modeling
Validates that architecture files contain necessary sections for comprehensive threat analysis
"""

import re
from typing import Dict, List, Tuple
from dataclasses import dataclass

@dataclass
class ValidationResult:
    """Results of architecture validation"""
    is_valid: bool
    score: float  # 0.0 to 100.0
    missing_sections: List[str]
    warnings: List[str]
    recommendations: List[str]
    found_sections: List[str]

class ArchitectureValidator:
    """Validates architecture files for threat modeling completeness"""
    
    def __init__(self):
        # Required sections for comprehensive threat modeling
        self.required_sections = {
            "components": {
                "keywords": ["component", "service", "microservice", "module", "system"],
                "weight": 20,
                "description": "System components and services"
            },
            "data_flows": {
                "keywords": ["data flow", "communication", "connection", "api", "endpoint", "request", "response"],
                "weight": 20,
                "description": "Data flows and communication patterns"
            },
            "authentication": {
                "keywords": ["auth", "authentication", "authorization", "jwt", "token", "login", "credential", "identity"],
                "weight": 15,
                "description": "Authentication and authorization mechanisms"
            },
            "data_storage": {
                "keywords": ["database", "storage", "cache", "data store", "persistence", "repository"],
                "weight": 15,
                "description": "Data storage and persistence layer"
            },
            "network": {
                "keywords": ["network", "firewall", "dmz", "zone", "boundary", "perimeter", "gateway", "load balancer"],
                "weight": 10,
                "description": "Network architecture and boundaries"
            },
            "external_services": {
                "keywords": ["external", "third-party", "integration", "api gateway", "external service"],
                "weight": 10,
                "description": "External services and integrations"
            },
            "security_controls": {
                "keywords": ["security", "encryption", "tls", "ssl", "https", "waf", "ids", "ips"],
                "weight": 10,
                "description": "Existing security controls"
            }
        }
        
        # Optional but recommended sections
        self.recommended_sections = {
            "users": {
                "keywords": ["user", "role", "admin", "customer", "actor"],
                "description": "User types and roles"
            },
            "deployment": {
                "keywords": ["deploy", "hosting", "cloud", "kubernetes", "docker", "container", "vm"],
                "description": "Deployment architecture"
            },
            "monitoring": {
                "keywords": ["monitoring", "logging", "audit", "metrics", "observability", "elk", "prometheus"],
                "description": "Monitoring and logging"
            },
            "compliance": {
                "keywords": ["compliance", "gdpr", "hipaa", "pci", "regulation", "privacy"],
                "description": "Compliance requirements"
            }
        }
        
    def validate(self, content: str) -> ValidationResult:
        """
        Validate architecture file content
        
        Args:
            content: Architecture file content as string
            
        Returns:
            ValidationResult with validation details
        """
        content_lower = content.lower()
        found_sections = []
        missing_sections = []
        warnings = []
        recommendations = []
        total_weight = 0
        achieved_weight = 0
        
        # Check required sections
        for section_name, section_info in self.required_sections.items():
            keywords = section_info["keywords"]
            weight = section_info["weight"]
            total_weight += weight
            
            # Check if any keyword is present
            found = any(keyword in content_lower for keyword in keywords)
            
            if found:
                found_sections.append(f"✅ {section_info['description']}")
                achieved_weight += weight
            else:
                missing_sections.append(f"❌ {section_info['description']}")
                warnings.append(f"Missing: {section_info['description']} - Consider adding details about {', '.join(keywords[:3])}")
        
        # Check recommended sections
        for section_name, section_info in self.recommended_sections.items():
            keywords = section_info["keywords"]
            found = any(keyword in content_lower for keyword in keywords)
            
            if found:
                found_sections.append(f"💡 {section_info['description']} (recommended)")
            else:
                recommendations.append(f"Consider adding: {section_info['description']} - Helps identify threats related to {', '.join(keywords[:3])}")
        
        # Calculate score
        score = (achieved_weight / total_weight) * 100 if total_weight > 0 else 0
        
        # Determine if valid (at least 60% of required sections)
        is_valid = score >= 60
        
        # Add general recommendations based on score
        if score < 40:
            recommendations.insert(0, "⚠️ Architecture description is minimal. Add more details about system components, data flows, and security controls.")
        elif score < 70:
            recommendations.insert(0, "💡 Architecture description is basic. Consider adding more details for comprehensive threat analysis.")
        elif score >= 90:
            recommendations.insert(0, "🎉 Excellent! Architecture description is comprehensive.")
        
        return ValidationResult(
            is_valid=is_valid,
            score=round(score, 1),
            missing_sections=missing_sections,
            warnings=warnings,
            recommendations=recommendations,
            found_sections=found_sections
        )
    
    def validate_file(self, file_path: str) -> ValidationResult:
        """
        Validate architecture file
        
        Args:
            file_path: Path to architecture file
            
        Returns:
            ValidationResult with validation details
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return self.validate(content)
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                score=0.0,
                missing_sections=[],
                warnings=[f"Error reading file: {str(e)}"],
                recommendations=["Ensure the file exists and is readable"],
                found_sections=[]
            )
    
    def generate_report(self, result: ValidationResult) -> str:
        """
        Generate a formatted validation report
        
        Args:
            result: ValidationResult object
            
        Returns:
            Formatted report string
        """
        report = []
        report.append("=" * 70)
        report.append("📋 ARCHITECTURE VALIDATION REPORT")
        report.append("=" * 70)
        report.append("")
        
        # Score
        if result.score >= 90:
            score_icon = "🟢"
        elif result.score >= 70:
            score_icon = "🟡"
        elif result.score >= 50:
            score_icon = "🟠"
        else:
            score_icon = "🔴"
        
        report.append(f"{score_icon} **Completeness Score: {result.score}%**")
        report.append(f"Status: {'✅ VALID' if result.is_valid else '❌ NEEDS IMPROVEMENT'}")
        report.append("")
        
        # Found sections
        if result.found_sections:
            report.append("## ✅ Found Sections:")
            for section in result.found_sections:
                report.append(f"  {section}")
            report.append("")
        
        # Missing sections
        if result.missing_sections:
            report.append("## ❌ Missing Required Sections:")
            for section in result.missing_sections:
                report.append(f"  {section}")
            report.append("")
        
        # Warnings
        if result.warnings:
            report.append("## ⚠️ Warnings:")
            for warning in result.warnings:
                report.append(f"  • {warning}")
            report.append("")
        
        # Recommendations
        if result.recommendations:
            report.append("## 💡 Recommendations:")
            for rec in result.recommendations:
                report.append(f"  • {rec}")
            report.append("")
        
        report.append("=" * 70)
        
        return "\n".join(report)
    
    def generate_template(self) -> str:
        """
        Generate a template architecture file with all recommended sections
        
        Returns:
            Template content as string
        """
        template = []
        template.append("# System Architecture Documentation")
        template.append("")
        template.append("## Overview")
        template.append("Brief description of the system and its purpose.")
        template.append("")
        
        template.append("## Components")
        template.append("List all major components, services, and modules:")
        template.append("- Component 1: Description and purpose")
        template.append("- Component 2: Description and purpose")
        template.append("")
        
        template.append("## Data Flows")
        template.append("Describe how data flows through the system:")
        template.append("- User → Frontend → API Gateway → Backend Services")
        template.append("- API requests and responses")
        template.append("- Database read/write operations")
        template.append("")
        
        template.append("## Authentication & Authorization")
        template.append("How users are authenticated and authorized:")
        template.append("- Authentication method (JWT, OAuth, SAML, etc.)")
        template.append("- Authorization mechanism (RBAC, ABAC, etc.)")
        template.append("- Session management")
        template.append("")
        
        template.append("## Data Storage")
        template.append("Database and storage systems:")
        template.append("- Primary database (PostgreSQL, MongoDB, etc.)")
        template.append("- Cache layer (Redis, Memcached, etc.)")
        template.append("- File storage (S3, Azure Blob, etc.)")
        template.append("")
        
        template.append("## Network Architecture")
        template.append("Network zones and boundaries:")
        template.append("- DMZ / Public zone")
        template.append("- Internal / Private zone")
        template.append("- Firewalls and network controls")
        template.append("")
        
        template.append("## External Services")
        template.append("Third-party integrations:")
        template.append("- Payment gateways")
        template.append("- Email services")
        template.append("- External APIs")
        template.append("")
        
        template.append("## Security Controls")
        template.append("Existing security measures:")
        template.append("- Encryption (TLS/SSL, data-at-rest encryption)")
        template.append("- Web Application Firewall (WAF)")
        template.append("- Intrusion Detection/Prevention (IDS/IPS)")
        template.append("")
        
        template.append("## User Roles")
        template.append("Different types of users:")
        template.append("- End users / Customers")
        template.append("- Administrators")
        template.append("- Service accounts")
        template.append("")
        
        template.append("## Deployment")
        template.append("How the system is deployed:")
        template.append("- Cloud provider (AWS, Azure, GCP, etc.)")
        template.append("- Container orchestration (Kubernetes, Docker Swarm, etc.)")
        template.append("- Infrastructure as Code (Terraform, CloudFormation, etc.)")
        template.append("")
        
        template.append("## Monitoring & Logging")
        template.append("Observability stack:")
        template.append("- Logging solution (ELK, Splunk, etc.)")
        template.append("- Metrics (Prometheus, Grafana, etc.)")
        template.append("- Alerting mechanisms")
        template.append("")
        
        template.append("## Compliance Requirements")
        template.append("Regulatory frameworks to comply with:")
        template.append("- GDPR, HIPAA, PCI-DSS, etc.")
        template.append("- Industry-specific regulations")
        template.append("")
        
        return "\n".join(template)

def main():
    """CLI interface for architecture validation"""
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(description="Validate architecture files for threat modeling")
    parser.add_argument('-f', '--file', help='Architecture file to validate')
    parser.add_argument('--template', action='store_true', help='Generate architecture template')
    parser.add_argument('--output', help='Output file for template')
    
    args = parser.parse_args()
    
    validator = ArchitectureValidator()
    
    if args.template:
        # Generate template
        template = validator.generate_template()
        if args.output:
            with open(args.output, 'w') as f:
                f.write(template)
            print(f"✅ Template saved to {args.output}")
        else:
            print(template)
    elif args.file:
        # Validate file
        result = validator.validate_file(args.file)
        report = validator.generate_report(result)
        print(report)
        
        # Exit with error code if not valid
        sys.exit(0 if result.is_valid else 1)
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
