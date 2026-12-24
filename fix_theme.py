with open('desktop/aria2dm_qt.py', 'r') as f:
    content = f.read()

# Replace the exact _apply_light_theme method
old_method = '''    def _apply_light_theme(self):
        """Apply light theme."""
        light_palette = QPalette()
        light_palette.setColor(QPalette.ColorRole.Window, QColor("#f8fafc"))
        light_palette.setColor(QPalette.ColorRole.WindowText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        light_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f3f4f6"))
        light_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#1e293b"))
        light_palette.setColor(QPalette.ColorRole.Text, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Button, QColor("#e2e8f0"))
        light_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.BrightText, QColor("#dc2626"))
        light_palette.setColor(QPalette.ColorRole.Highlight, QColor("#06b6d4"))
        light_palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        QApplication.instance().setPalette(light_palette)'''

new_method = '''    def _apply_light_theme(self):
        """Apply light theme."""
        light_palette = QPalette()
        light_palette.setColor(QPalette.ColorRole.Window, QColor("#f8fafc"))
        light_palette.setColor(QPalette.ColorRole.WindowText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        light_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f3f4f6"))
        light_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#1e293b"))
        light_palette.setColor(QPalette.ColorRole.Text, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Button, QColor("#e2e8f0"))
        light_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.BrightText, QColor("#dc2626"))
        light_palette.setColor(QPalette.ColorRole.Highlight, QColor("#06b6d4"))
        light_palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        QApplication.instance().setPalette(light_palette)
        
        # Light theme QSS
        QApplication.instance().setStyleSheet("""
            QLineEdit, QSpinBox, QComboBox {
                background: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 5px;
                padding: 4px 6px;
                font-size: 12px;
            }
            QLineEdit::placeholder { color: #94a3b8; }
            QLineEdit:focus { border: 1px solid #06b6d4; }

            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #cbd5e1;
                border-radius: 3px;
                background: #ffffff;
            }
            QCheckBox::indicator:checked {
                background: #06b6d4;
                border: 1px solid #06b6d4;
            }

            QComboBox {
                background: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 5px;
                padding: 4px 6px;
                min-width: 120px;
            }
            QComboBox::drop-down {
                border: none;
            }

            QStatusBar {
                background: #f8fafc;
                color: #0f172a;
                border-top: 1px solid #cbd5e1;
                padding: 4px 8px;
            }
            QStatusBar ::label { color: #0f172a; }
            QStatusBar ::indicator { width: 12px; }
            
            QTableWidget {
                background: #f8fafc;
                alternate-background-color: #f3f4f6;
                color: #0f172a;
                gridline-color: #cbd5e1;
                border: none;
                selection-background-color: #06b6d4;
                selection-color: #ffffff;
            }
            QHeaderView::section {
                background: #e2e8f0;
                color: #64748b;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #cbd5e1;
                font-weight: bold;
                font-size: 11px;
            }
            QTableWidget::item {
                padding: 6px;
                border-bottom: 1px solid #cbd5e1;
            }
            
            QTreeWidget {
                background: #f1f5f9;
                color: #0f172a;
                border: none;
                border-right: 1px solid #cbd5e1;
                font-size: 12px;
                padding-top: 4px;
            }
            QTreeWidget::item {
                padding: 6px 8px;
                border-radius: 4px;
                margin: 1px 4px;
            }
            QTreeWidget::item:hover {
                background: #e2e8f0;
                color: #0f172a;
            }
            QTreeWidget::item:selected {
                background: #06b6d4;
                color: #ffffff;
            }
            
            QToolBar {
                background: #f1f5f9;
                border-bottom: 1px solid #cbd5e1;
                padding: 6px;
                spacing: 4px;
            }
            QToolButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 4px 8px;
                color: #0f172a;
                font-size: 11px;
                font-weight: 500;
            }
            QToolButton:hover {
                background: #e2e8f0;
                border: 1px solid #cbd5e1;
            }
            QToolButton:pressed {
                background: #cbd5e1;
            }""")'''

content = content.replace(old_method, new_method)

with open('desktop/aria2dm_qt.py', 'w') as f:
    f.write(content)

print("Updated _apply_light_theme method")