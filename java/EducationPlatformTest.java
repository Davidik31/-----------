import java.time.LocalDate;
import java.util.*;

public final class EducationPlatformTest {
  static int count;
  static void check(boolean value) {
    count++;
    if (!value) throw new AssertionError("Check " + count);
  }
  public static void main(String[] args) {
    var day = LocalDate.of(2026,11,20);
    var module = new EducationPlatform.ModuleProgress("M1",1,true,80.0);
    var admission = EducationPlatform.checkAdmission(List.of(module));
    check(admission.admitted()); check(admission.progress() == 100);
    check(!EducationPlatform.checkAdmission(List.of()).admitted());
    var weighted = EducationPlatform.checkAdmission(List.of(module,
        new EducationPlatform.ModuleProgress("M2",3,false,null)));
    check(weighted.progress() == 25); check(weighted.debts().equals(List.of("M2")));
    var grade = EducationPlatform.gradeTest(List.of(
        new EducationPlatform.SingleQuestion(1,2,"a"),
        new EducationPlatform.MultipleQuestion(2,4,Set.of("a","c")),
        new EducationPlatform.TextQuestion(3,4,Set.of("Ёлка"))),
        Map.of(1,"a",2,List.of("a","c"),3,"  ЕЛКА "),70);
    check(grade.passed()); check(grade.percent() == 100);
    check(new EducationPlatform.MultipleQuestion(1,4,Set.of("a","b")).grade(List.of("a")) == 2);
    check(new EducationPlatform.MultipleQuestion(1,4,Set.of("a","b")).grade(List.of("a","x")) == 0);
    check(!EducationPlatform.gradeTest(List.of(),Map.of(),0).passed());
    check(EducationPlatform.validateSnils("112-233-445 95"));
    check(!EducationPlatform.validateSnils("11223344596"));
    check(!EducationPlatform.validateSnils("x11223344595"));
    check(!EducationPlatform.validateSnils("00000000000"));
    var registry = new EducationPlatform.InMemoryRegistry();
    // Заглушка разрешена ТОЛЬКО в проверочном модуле, это не УКЭП.
    var service = new EducationPlatform.DocumentService(registry,(c,s)->s.equals("TEST"));
    var person = new EducationPlatform.Person("Тестовый","Слушатель","1990-04-12","11223344595","ВО");
    var program = new EducationPlatform.Program("Основы Java","ПК",72);
    var doc = service.prepare(person,program,admission,grade,day).document();
    check(doc.status() == EducationPlatform.Status.DRAFT);
    check(doc.issueDate() == null); check(registry.issued().isEmpty());
    check(!service.issue(doc,true,day).ok());
    check(!service.sign(doc,"WRONG",day).ok());
    check(doc.status() == EducationPlatform.Status.DRAFT);
    check(service.sign(doc,"TEST",day).ok());
    check(doc.issueDate() == null);
    check(!service.issue(doc,false,day).ok());
    check(!service.issue(doc,true,day.minusDays(1)).ok());
    check(service.issue(doc,true,day).ok());
    check(doc.status() == EducationPlatform.Status.ISSUED);
    check(registry.issued().size() == 1);
    check(!service.issue(doc,true,day).ok());
    int before = registry.reservedCount();
    check(!service.prepare(person,program,weighted,grade,day).ok());
    check(registry.reservedCount() == before);
    check(service.prepare(person,program,admission,grade,LocalDate.of(2027,1,1))
        .document().number().equals("ПК-2027-000001"));
    var report = EducationPlatform.groupReport(List.of(
        new EducationPlatform.Listener(1,"A",List.of(module),grade),
        new EducationPlatform.Listener(2,"B",List.of(),grade),
        new EducationPlatform.Listener(3,"C",List.of(module),null)));
    check(report.finished() == 1); check(report.completionRate() == 33.3);
    check(report.atRisk().size() == 1);
    check(EducationPlatform.groupReport(List.of()).listeners() == 0);
    System.out.println("OK: " + count + " checks");
  }
}
