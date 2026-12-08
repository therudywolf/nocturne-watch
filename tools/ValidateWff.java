// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// Проверка watchface.xml по официальной XSD-схеме Watch Face Format.
//
//   java tools/ValidateWff.java <путь-к-документам-схемы>/4/watchface.xsd watchface.xml
//
// Схема — из github.com/google/watchface (third_party/wff/specification/
// documents/<версия>). Это XSD 1.0, поэтому хватает валидатора из JDK.
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXParseException;

public class ValidateWff {
  public static void main(String[] args) throws Exception {
    if (args.length < 2) {
      System.err.println("usage: ValidateWff <watchface.xsd> <watchface.xml>...");
      System.exit(2);
    }
    SchemaFactory f = SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);
    Schema schema = f.newSchema(new File(args[0]));
    int errors = 0;
    for (int i = 1; i < args.length; i++) {
      final int[] n = {0};
      Validator v = schema.newValidator();
      final String name = args[i];
      v.setErrorHandler(new ErrorHandler() {
        public void warning(SAXParseException e) { report("WARN", e); }
        public void error(SAXParseException e) { n[0]++; report("ERROR", e); }
        public void fatalError(SAXParseException e) { n[0]++; report("FATAL", e); }
        void report(String kind, SAXParseException e) {
          System.out.println(kind + " " + name + ":" + e.getLineNumber() + ":" + e.getColumnNumber()
              + " " + e.getMessage());
        }
      });
      v.validate(new StreamSource(new File(name)));
      System.out.println(name + ": " + (n[0] == 0 ? "OK" : n[0] + " error(s)"));
      errors += n[0];
    }
    System.exit(errors == 0 ? 0 : 1);
  }
}
