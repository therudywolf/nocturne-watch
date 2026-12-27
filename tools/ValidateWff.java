// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
// Проверка watchface.xml по официальной XSD-схеме Watch Face Format.
//
//   java -cp <validator-push-cli.jar> tools/ValidateWff.java <путь-к-документам-схемы>/5/watchface.xsd watchface.xml
//
// Схема — из github.com/google/watchface (third_party/wff/specification/
// documents/<версия>). Для исходной XSD 1.1 нужен Xerces. Проверка адаптированной
// схемы встроенным валидатором JDK включается отдельно через -Dwff.relaxed=true.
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
    String schemaLanguage = Boolean.getBoolean("wff.relaxed")
        ? XMLConstants.W3C_XML_SCHEMA_NS_URI : "http://www.w3.org/XML/XMLSchema/v1.1";
    SchemaFactory f = SchemaFactory.newInstance(schemaLanguage);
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
