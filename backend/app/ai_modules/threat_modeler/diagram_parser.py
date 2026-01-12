#!/usr/bin/env python3
"""
Diagram Parser for Threat Modeling using existing libraries
Converts diagrams to markdown using specialized parsers
"""

from pathlib import Path
from typing import Dict, List, Optional
import tempfile
import os


class DiagramConverter:
    """Convert various diagram formats to markdown using existing libraries"""
    
    def __init__(self):
        self.supported_formats = {
            '.vsdx': self._convert_visio,
            '.drawio': self._convert_drawio,
            '.xml': self._convert_drawio,
            '.png': self._convert_image,
            '.jpg': self._convert_image,
            '.jpeg': self._convert_image
        }
    
    def convert_to_markdown(self, file_path: str) -> str:
        """
        Convert diagram file to markdown format
        
        Args:
            file_path: Path to diagram file
            
        Returns:
            Markdown string with extracted architecture
        """
        file_ext = Path(file_path).suffix.lower()
        
        if file_ext not in self.supported_formats:
            raise ValueError(f"Unsupported format: {file_ext}. Supported: {list(self.supported_formats.keys())}")
        
        print(f"🔄 Converting {file_ext} file to markdown...")
        
        converter_func = self.supported_formats[file_ext]
        return converter_func(file_path)
    
    def _convert_visio(self, file_path: str) -> str:
        """Convert Visio by first converting to Draw.io, then parsing"""
        print("📋 Step 1: Converting Visio to Draw.io format for better parsing...")
        
        try:
            # Create temporary Draw.io file
            temp_drawio = file_path.rsplit('.', 1)[0] + '_temp.drawio'
            
            # Convert Visio to Draw.io
            success = self._visio_to_drawio(file_path, temp_drawio)
            
            if success and os.path.exists(temp_drawio):
                print("✅ Step 2: Visio converted to Draw.io successfully")
                print("📦 Step 3: Parsing Draw.io XML...")
                
                # Parse the Draw.io file
                markdown = self._convert_drawio(temp_drawio)
                
                # Clean up temp file
                try:
                    os.remove(temp_drawio)
                    print("🧹 Cleaned up temporary Draw.io file")
                except:
                    print(f"⚠️ Temporary file kept at: {temp_drawio}")
                
                return markdown
            else:
                print("⚠️ Visio-to-Draw.io conversion had issues, trying direct parsing...")
                return self._convert_visio_direct(file_path)
                
        except Exception as e:
            print(f"⚠️ Error in conversion pipeline: {e}")
            print("📦 Falling back to direct Visio parsing...")
            return self._convert_visio_direct(file_path)
    
    def _visio_to_drawio(self, vsdx_path: str, drawio_path: str) -> bool:
        """Convert Visio to Draw.io format"""
        try:
            from vsdx import VisioFile
            import xml.etree.ElementTree as ET
            
            with VisioFile(vsdx_path) as vis:
                page = vis.pages[0]
                
                # Create Draw.io XML structure
                root = ET.Element('mxfile')
                root.set('host', 'Converted from Visio')
                root.set('type', 'device')
                
                diagram = ET.SubElement(root, 'diagram')
                diagram.set('id', 'visio-conversion')
                diagram.set('name', page.name)
                
                graph_model = ET.SubElement(diagram, 'mxGraphModel')
                graph_model.set('dx', '1200')
                graph_model.set('dy', '800')
                graph_model.set('grid', '1')
                graph_model.set('gridSize', '10')
                
                root_cell = ET.SubElement(graph_model, 'root')
                
                # Add default cells
                cell_0 = ET.SubElement(root_cell, 'mxCell')
                cell_0.set('id', '0')
                
                cell_1 = ET.SubElement(root_cell, 'mxCell')
                cell_1.set('id', '1')
                cell_1.set('parent', '0')
                
                next_id = 2
                shape_id_map = {}
                
                # Extract shapes recursively
                def process_shapes(shapes_list):
                    nonlocal next_id
                    
                    for shape in shapes_list:
                        if shape.text:
                            text = shape.text.strip()
                            
                            # Create Draw.io cell
                            cell = ET.SubElement(root_cell, 'mxCell')
                            cell_id = str(next_id)
                            cell.set('id', cell_id)
                            cell.set('value', text)
                            cell.set('style', 'rounded=1;whiteSpace=wrap;html=1;')
                            cell.set('vertex', '1')
                            cell.set('parent', '1')
                            
                            # Add geometry
                            geometry = ET.SubElement(cell, 'mxGeometry')
                            geometry.set('x', str(100 + (next_id * 20) % 400))
                            geometry.set('y', str(100 + (next_id * 30) % 300))
                            geometry.set('width', '120')
                            geometry.set('height', '60')
                            geometry.set('as', 'geometry')
                            
                            shape_id_map[shape.ID] = cell_id
                            next_id += 1
                            
                            print(f"  📦 Converted: {text}")
                        
                        # Process child shapes
                        if hasattr(shape, 'child_shapes') and shape.child_shapes:
                            process_shapes(shape.child_shapes)
                
                # Process all shapes
                if hasattr(page, 'child_shapes'):
                    process_shapes(page.child_shapes)
                
                # Add connections (simplified - Draw.io will handle layout)
                # Note: vsdx connection handling is complex, this is a basic version
                
                # Write Draw.io XML
                tree = ET.ElementTree(root)
                ET.indent(tree, space='  ')
                tree.write(drawio_path, encoding='utf-8', xml_declaration=True)
                
                print(f"✅ Created Draw.io file with {next_id - 2} shapes")
                return True
                
        except Exception as e:
            print(f"⚠️ Visio-to-Draw.io conversion error: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _convert_visio_direct(self, file_path: str) -> str:
        """Direct Visio parsing (fallback)"""
        try:
            from vsdx import VisioFile
            
            print("📦 Using direct vsdx library parsing...")
            
            with VisioFile(file_path) as vis:
                page = vis.pages[0]
                
                components = []
                connections = []
                shape_map = {}
                
                print(f"📄 Processing page: {page.name}")
                
                # Recursively extract all shapes
                def extract_shapes(shapes_list, depth=0):
                    for shape in shapes_list:
                        text = shape.text
                        if text:
                            text = text.strip()
                            shape_type = self._classify_component(text)
                            
                            if 'ignored' not in shape_type.lower():
                                shape_id = shape.ID
                                components.append({
                                    'name': text,
                                    'type': shape_type,
                                    'id': shape_id
                                })
                                shape_map[shape_id] = text
                                print(f"{'  ' * depth}📦 {text} ({shape_type})")
                        
                        if hasattr(shape, 'child_shapes') and shape.child_shapes:
                            extract_shapes(shape.child_shapes, depth + 1)
                
                if hasattr(page, 'child_shapes'):
                    extract_shapes(page.child_shapes)
                
                print(f"✅ Extracted {len(components)} components")
                
                return self._generate_markdown(components, connections, 'Visio')
                
        except ImportError:
            print("⚠️ vsdx library not installed. Install with: pip install vsdx")
            return self._fallback_conversion(file_path, 'Visio')
        except Exception as e:
            print(f"⚠️ Error with direct vsdx parsing: {e}")
            import traceback
            traceback.print_exc()
            return self._fallback_conversion(file_path, 'Visio')
    
    def _convert_drawio(self, file_path: str) -> str:
        """Convert Draw.io using XML parsing"""
        try:
            import xml.etree.ElementTree as ET
            
            print("📦 Parsing Draw.io XML...")
            
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            components = []
            connections = []
            shape_map = {}
            
            # Find all mxCells
            for cell in root.iter('mxCell'):
                cell_id = cell.get('id')
                value = cell.get('value', '')
                
                if value and cell.get('vertex') == '1':
                    # It's a shape
                    import html
                    text = html.unescape(value).strip()
                    shape_type = self._classify_component(text)
                    
                    # Skip UI artifacts
                    if 'ignored' not in shape_type.lower():
                        components.append({
                            'name': text,
                            'type': shape_type,
                            'id': cell_id
                        })
                        shape_map[cell_id] = text
                        print(f"📦 {text} ({shape_type})")
                
                elif cell.get('edge') == '1':
                    # It's a connection
                    source = cell.get('source')
                    target = cell.get('target')
                    if source and target:
                        import html
                        connections.append({
                            'from': source,
                            'to': target,
                            'label': html.unescape(value) if value else ''
                        })
            
            # Resolve connection names
            resolved_connections = []
            for conn in connections:
                from_name = shape_map.get(conn['from'], 'Unknown')
                to_name = shape_map.get(conn['to'], 'Unknown')
                
                # Only add if both endpoints are known
                if from_name != 'Unknown' and to_name != 'Unknown':
                    resolved_connections.append({
                        'from': from_name,
                        'to': to_name,
                        'label': conn.get('label', '')
                    })
                    print(f"🔗 {from_name} → {to_name}")
            
            print(f"✅ Extracted {len(components)} components, {len(resolved_connections)} connections")
            
            return self._generate_markdown(components, resolved_connections, 'Draw.io')
            
        except Exception as e:
            print(f"⚠️ Error parsing Draw.io: {e}")
            import traceback
            traceback.print_exc()
            return self._fallback_conversion(file_path, 'Draw.io')
    
    def _convert_image(self, file_path: str) -> str:
        """Convert image using OCR (pytesseract) or vision AI"""
        try:
            from PIL import Image
            import pytesseract
            
            print("📷 Using OCR to extract text from image...")
            
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img)
            
            # Parse extracted text
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            
            components = []
            for line in lines:
                if line and len(line) > 2:
                    shape_type = self._classify_component(line)
                    if 'ignored' not in shape_type.lower():
                        components.append({
                            'name': line,
                            'type': shape_type
                        })
            
            return self._generate_markdown(components, [], 'Image OCR')
            
        except ImportError:
            print("⚠️ pytesseract not installed. Install with: pip install pytesseract pillow")
            print("⚠️ Also install tesseract: sudo apt-get install tesseract-ocr")
            return self._fallback_conversion(file_path, 'Image')
        except Exception as e:
            print(f"⚠️ Error with OCR: {e}")
            return self._fallback_conversion(file_path, 'Image')
    
    def _classify_component(self, text: str) -> str:
        """Classify component type based on text"""
        text_lower = text.lower()
        
        # Filter out drawing artifacts and noise
        noise_patterns = [
            'com.lucidchart', 'line', 'shape', 'block', 'untitled',
            'sheet', 'page', 'layer', 'group', 'container'
        ]
        
        if any(artifact in text_lower for artifact in noise_patterns):
            return 'UI Element (ignored)'
        
        # Filter very short or very long text (likely noise)
        if len(text.strip()) < 2 or len(text.strip()) > 200:
            return 'UI Element (ignored)'
        
        # Classify based on keywords
        if any(word in text_lower for word in ['database', 'db', 'sql', 'postgres', 'mysql', 'storage', 'data store']):
            return 'Database'
        elif any(word in text_lower for word in ['user', 'admin', 'customer', 'actor', 'person', 'role']):
            return 'User/Actor'
        elif any(word in text_lower for word in ['server', 'service', 'api', 'backend', 'microservice', 'application']):
            return 'Service/Server'
        elif any(word in text_lower for word in ['firewall', 'waf', 'gateway', 'load balancer', 'proxy', 'security']):
            return 'Security Component'
        elif any(word in text_lower for word in ['cloud', 'external', 'third-party', 'aws', 'azure', 'gcp']):
            return 'External Service'
        elif any(word in text_lower for word in ['process', 'activity', 'task', 'step', 'workflow']):
            return 'Process/Activity'
        elif '?' in text or any(word in text_lower for word in ['decision', 'if', 'check', 'validate']):
            return 'Decision Point'
        else:
            return 'Component'
    
    def _generate_markdown(self, components: List[Dict], connections: List[Dict], source: str) -> str:
        """Generate markdown from extracted components"""
        md = []
        md.append(f"# System Architecture (Extracted from {source})")
        md.append("")
        
        md.append("## Overview")
        md.append(f"Architecture extracted from {source} diagram file.")
        md.append(f"Total components extracted: {len(components)}")
        md.append(f"Total connections extracted: {len(connections)}")
        md.append("")
        
        # Group components by type
        component_groups = {}
        for comp in components:
            comp_type = comp['type']
            if comp_type not in component_groups:
                component_groups[comp_type] = []
            component_groups[comp_type].append(comp)
        
        # Only show meaningful components (filter UI artifacts)
        filtered_groups = {k: v for k, v in component_groups.items() if 'ignored' not in k.lower()}
        
        if filtered_groups:
            md.append("## Components and Services")
            for comp_type, comps in sorted(filtered_groups.items()):
                md.append(f"\n### {comp_type}")
                for comp in comps:
                    md.append(f"- **{comp['name']}**")
            md.append("")
        else:
            md.append("## Components and Services")
            md.append("*No components detected in diagram. Please describe your system components.*")
            md.append("")
        
        if connections:
            md.append("## Data Flows and Communication Patterns")
            for conn in connections:
                if conn.get('label'):
                    md.append(f"- {conn['from']} → {conn['to']}: {conn['label']}")
                else:
                    md.append(f"- {conn['from']} → {conn['to']}")
            md.append("")
        else:
            md.append("## Data Flows and Communication Patterns")
            md.append("*No data flows detected. Please describe communication patterns between components.*")
            md.append("")
        
        # Add required sections for validation
        md.append("## Authentication and Authorization")
        md.append("*Please describe authentication mechanisms used in your system*")
        md.append("")
        
        md.append("## Data Storage and Persistence")
        databases = component_groups.get('Database', [])
        if databases:
            md.append("**Identified Databases:**")
            for db in databases:
                md.append(f"- {db['name']}")
            md.append("")
            md.append("*Please provide additional details about data storage mechanisms*")
        else:
            md.append("*Please describe data storage mechanisms*")
        md.append("")
        
        md.append("## Network Architecture and Security Zones")
        md.append("*Please describe network zones and boundaries*")
        md.append("")
        
        md.append("## External Services and Integrations")
        externals = component_groups.get('External Service', [])
        if externals:
            md.append("**Identified External Services:**")
            for ext in externals:
                md.append(f"- {ext['name']}")
            md.append("")
            md.append("*Please provide additional details about external integrations*")
        else:
            md.append("*Please list external services and third-party integrations*")
        md.append("")
        
        # Add summary at the end
        md.append("---")
        md.append("## Summary")
        md.append(f"- **Total Components**: {len([c for c in components if 'ignored' not in c['type'].lower()])}")
        md.append(f"- **Total Data Flows**: {len(connections)}")
        if filtered_groups:
            md.append(f"- **Component Types**: {', '.join(sorted(filtered_groups.keys()))}")
        md.append("")
        md.append("*Please review and enhance the above sections with additional security-relevant details.*")
        
        return "\n".join(md)
    
    def _fallback_conversion(self, file_path: str, format_type: str) -> str:
        """Fallback when library parsing fails"""
        return f"""# System Architecture (Extracted from {format_type})

## Overview
Unable to fully parse {format_type} file. Please manually describe your architecture.

## Components and Services
*Please list your system components*

## Data Flows and Communication Patterns
*Please describe data flows between components*

## Authentication and Authorization
*Please describe authentication mechanisms*

## Data Storage and Persistence
*Please describe data storage*

## Network Architecture and Security Zones
*Please describe network architecture*

## External Services and Integrations
*Please list external services*
"""
    
    @staticmethod
    def is_diagram_file(file_path: str) -> bool:
        """Check if file is a supported diagram format"""
        file_ext = Path(file_path).suffix.lower()
        return file_ext in ['.vsdx', '.drawio', '.xml', '.png', '.jpg', '.jpeg']


def main():
    """CLI interface for diagram conversion"""
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(description="Convert diagram files to markdown for threat modeling")
    parser.add_argument('-f', '--file', required=True, help='Diagram file to convert')
    parser.add_argument('-o', '--output', help='Output markdown file (default: stdout)')
    
    args = parser.parse_args()
    
    try:
        converter = DiagramConverter()
        markdown = converter.convert_to_markdown(args.file)
        
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(markdown)
            print(f"\n✅ Converted diagram saved to {args.output}")
        else:
            print("\n" + "="*70)
            print(markdown)
            print("="*70)
            
    except Exception as e:
        print(f"❌ Error: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()