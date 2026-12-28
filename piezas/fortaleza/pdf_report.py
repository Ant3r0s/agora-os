import html,json,sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QTextDocument,QPageSize
from PyQt6.QtPrintSupport import QPrinter
row=json.loads(Path(sys.argv[1]).read_text());raw=Path(sys.argv[2]).read_text(errors='replace');short=raw[:60000]
if len(raw)>60000:short+='\n[Salida recortada en el PDF. La evidencia completa está en salida.log e informe.html.]'
app=QApplication([]);doc=QTextDocument();doc.setHtml('<h1 style="color:#ae303b">ÁGORA ▚ LEGACY</h1><h2>'+html.escape(row['title'])+'</h2><p>Estado: '+html.escape(row['status'])+' · salida '+str(row.get('exit_code'))+'</p><p>Objetivo: '+html.escape(row.get('target') or 'Herramienta local')+'</p><p>Duración: '+str(row.get('seconds'))+' s</p><pre>'+html.escape(' '.join(row['command']))+'</pre><hr><pre style="font:9pt monospace">'+html.escape(short)+'</pre>');printer=QPrinter(QPrinter.PrinterMode.HighResolution);printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat);printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4));printer.setOutputFileName(sys.argv[3]);doc.print(printer)
