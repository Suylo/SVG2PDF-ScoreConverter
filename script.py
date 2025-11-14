import os
import re
from pathlib import Path
from typing import List
import subprocess
import tempfile
from dataclasses import dataclass
import tkinter as tk
from tkinter import filedialog, messagebox

try:
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPDF
    from PyPDF2 import PdfMerger
    CAIROSVG_AVAILABLE = False
    try:
        import cairosvg
        CAIROSVG_AVAILABLE = True
    except (ImportError, OSError):
        pass  # CairoSVG optionnel (nécessite des libs système sur Windows)
except ImportError as e:
    print(f"Erreur : {e}")
    print("\nInstallez les dépendances avec :")
    print("pip install svglib reportlab PyPDF2")
    exit(1)


@dataclass
class PartitionFile:
    """Représente un fichier de partition avec son ordre"""
    path: Path
    order: int

    def __lt__(self, other):
        return self.order < other.order


class SVGPartitionConverter:
    """Convertisseur de partitions SVG vers PDF unifié"""

    def __init__(self, source_dir: str, output_file: str = "partition_complete.pdf"):
        self.source_dir = Path(source_dir)
        self.output_file = Path(output_file)
        self.temp_dir = None

    def extract_number(self, filename: str) -> int:
        """Extrait le numéro d'ordre du fichier"""
        patterns = [
            r'_(\d+)\.svg$',
            r'score[_-]?(\d+)\.svg$',
            r'partition[_-]?(\d+)\.svg$',
            r'(\d+)\.svg$'
        ]

        for pattern in patterns:
            match = re.search(pattern, filename, re.IGNORECASE)
            if match:
                return int(match.group(1))

        return 0

    def find_svg_files(self) -> List[PartitionFile]:
        """Trouve et trie tous les fichiers SVG"""
        svg_files = []

        if not self.source_dir.exists():
            raise FileNotFoundError(f"Le dossier {self.source_dir} n'existe pas")

        for file_path in self.source_dir.glob("*.svg"):
            order = self.extract_number(file_path.name)
            svg_files.append(PartitionFile(file_path, order))

        if not svg_files:
            raise FileNotFoundError(f"Aucun fichier SVG trouvé dans {self.source_dir}")

        svg_files.sort()

        print(f"✓ {len(svg_files)} fichiers SVG trouvés")
        for pf in svg_files:
            print(f"  [{pf.order}] {pf.path.name}")

        return svg_files

    def convert_svg_to_pdf(self, svg_path: Path, pdf_path: Path, method: str = 'svglib') -> bool:
        """Convertit un SVG en PDF avec différentes méthodes"""
        try:
            if method == 'cairosvg':
                if not CAIROSVG_AVAILABLE:
                    raise ImportError("CairoSVG non disponible sur ce système")
                cairosvg.svg2pdf(url=str(svg_path), write_to=str(pdf_path))

            elif method == 'svglib':
                drawing = svg2rlg(str(svg_path))
                if drawing is None:
                    raise ValueError("Impossible de lire le fichier SVG")
                renderPDF.drawToFile(drawing, str(pdf_path))

            elif method == 'inkscape':
                subprocess.run([
                    'inkscape',
                    str(svg_path),
                    '--export-filename=' + str(pdf_path)
                ], check=True, capture_output=True)

            return pdf_path.exists()

        except Exception as e:
            print(f"✗ Erreur lors de la conversion de {svg_path.name}: {e}")
            return False

    def merge_pdfs(self, pdf_files: List[Path]) -> None:
        """Fusionne plusieurs PDFs en un seul"""
        merger = PdfMerger()

        print(f"\n📄 Fusion de {len(pdf_files)} PDFs...")

        for pdf_path in pdf_files:
            if pdf_path.exists():
                merger.append(str(pdf_path))
                print(f"  ✓ Ajouté : {pdf_path.name}")

        merger.write(str(self.output_file))
        merger.close()

        print(f"\n✅ PDF final créé : {self.output_file}")
        print(f"   Taille : {self.output_file.stat().st_size / 1024:.2f} KB")

    def convert_all(self, conversion_method: str = 'svglib') -> None:
        """Convertit tous les SVG et les fusionne"""
        print(f"🎵 Conversion des partitions SVG vers PDF\n")
        print(f"Dossier source : {self.source_dir}")
        print(f"Méthode : {conversion_method}\n")

        partition_files = self.find_svg_files()

        with tempfile.TemporaryDirectory() as temp_dir:
            self.temp_dir = Path(temp_dir)
            pdf_files = []

            print(f"\n🔄 Conversion en cours...")

            for idx, partition in enumerate(partition_files, 1):
                pdf_path = self.temp_dir / f"temp_{idx:03d}.pdf"

                print(f"  [{idx}/{len(partition_files)}] {partition.path.name} → ", end="")

                if self.convert_svg_to_pdf(partition.path, pdf_path, conversion_method):
                    pdf_files.append(pdf_path)
                    print("✓")
                else:
                    print("✗ ÉCHEC")

            if not pdf_files:
                raise RuntimeError("Aucun PDF n'a pu être généré")

            self.merge_pdfs(pdf_files)

    def convert_with_fallback(self) -> None:
        """Convertit avec fallback sur différentes méthodes"""
        methods = ['svglib', 'inkscape']
        if CAIROSVG_AVAILABLE:
            methods.insert(0, 'cairosvg')

        for method in methods:
            try:
                print(f"\nTentative avec la méthode : {method}")
                self.convert_all(conversion_method=method)
                return
            except Exception as e:
                print(f"✗ Échec avec {method}: {e}")
                continue

        raise RuntimeError("Toutes les méthodes de conversion ont échoué")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Convertisseur SVG vers PDF")
        self.geometry("460x180")
        self.resizable(False, False)

        # Source directory
        self.label_dir = tk.Label(self, text="Dossier des fichiers SVG :")
        self.label_dir.pack(pady=(15, 0))

        frame_dir = tk.Frame(self)
        frame_dir.pack(padx=10, fill='x')

        self.entry_dir = tk.Entry(frame_dir, width=50)
        self.entry_dir.pack(side='left', expand=True, fill='x')

        self.btn_browse_dir = tk.Button(frame_dir, text="Parcourir...", command=self.browse_directory)
        self.btn_browse_dir.pack(side='right')

        # Output file
        self.label_out = tk.Label(self, text="Fichier PDF de sortie :")
        self.label_out.pack(pady=(10, 0))

        frame_out = tk.Frame(self)
        frame_out.pack(padx=10, fill='x')

        self.entry_out = tk.Entry(frame_out, width=50)
        self.entry_out.pack(side='left', expand=True, fill='x')

        self.btn_browse_out = tk.Button(frame_out, text="Parcourir...", command=self.browse_output_file)
        self.btn_browse_out.pack(side='right')

        # Convert button
        self.btn_convert = tk.Button(self, text="Convertir", command=self.start_conversion, bg='#4CAF50', fg='white', font=('Arial', 12, 'bold'))
        self.btn_convert.pack(pady=20)

    def browse_directory(self):
        dir_selected = filedialog.askdirectory()
        if dir_selected:
            self.entry_dir.delete(0, tk.END)
            self.entry_dir.insert(0, dir_selected)

    def browse_output_file(self):
        file_selected = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile="partition_complete.pdf"
        )
        if file_selected:
            self.entry_out.delete(0, tk.END)
            self.entry_out.insert(0, file_selected)

    def start_conversion(self):
        source_dir = self.entry_dir.get().strip()
        output_file = self.entry_out.get().strip()

        if not source_dir or not Path(source_dir).exists():
            messagebox.showerror("Erreur", "Veuillez sélectionner un dossier source valide.")
            return

        if not output_file:
            messagebox.showerror("Erreur", "Veuillez indiquer un fichier PDF de sortie valide.")
            return

        try:
            converter = SVGPartitionConverter(source_dir, output_file)
            # On lance la conversion avec fallback automatique
            converter.convert_with_fallback()
            messagebox.showinfo("Succès", f"PDF généré avec succès :\n{output_file}")
        except Exception as e:
            messagebox.showerror("Erreur", str(e))


if __name__ == "__main__":
    app = App()
    app.mainloop()
