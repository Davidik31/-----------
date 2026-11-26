import java.time.LocalDate;
import java.util.*;

/** Однопоточное учебное ядро ДПО. Java 21, без сторонних библиотек. */
public final class EducationPlatform {
  public record ModuleProgress(String id, double weight,
      boolean completed, Double score) {
    public ModuleProgress {
      if (weight <= 0 || (score != null && (score < 0 || score > 100))) {
        throw new IllegalArgumentException("Invalid module");
      }
    }
  }
  public record Admission(double progress, boolean admitted, List<String> debts) {
    public Admission { debts = List.copyOf(debts); }
  }
  static double round1(double n) { return Math.round(n * 10) / 10.0; }
  public static Admission checkAdmission(List<ModuleProgress> modules) {
    double total = 0, completed = 0;
    var debts = new ArrayList<String>();
    for (var module : modules) {
      total += module.weight();
      if (module.completed()) completed += module.weight();
      if (!module.completed() || module.score() == null || module.score() < 60) {
        debts.add(module.id());
      }
    }
    return new Admission(total == 0 ? 0 : round1(100 * completed / total),
        !modules.isEmpty() && debts.isEmpty(), debts);
  }
  public abstract static class Question {
    private final int id;
    private final double points;
    protected Question(int id, double points) {
      if (points <= 0) throw new IllegalArgumentException("Invalid points");
      this.id = id; this.points = points;
    }
    public int id() { return id; }
    public double points() { return points; }
    public abstract double grade(Object answer);
  }
  public static final class SingleQuestion extends Question {
    private final String correct;
    public SingleQuestion(int id, double points, String correct) {
      super(id, points); this.correct = correct;
    }
    public double grade(Object answer) {
      return correct.equals(answer) ? points() : 0;
    }
  }
  public static final class MultipleQuestion extends Question {
    private final Set<String> correct;
    public MultipleQuestion(int id, double points, Set<String> correct) {
      super(id, points);
      if (correct.isEmpty()) throw new IllegalArgumentException("No correct answers");
      this.correct = Set.copyOf(correct);
    }
    public double grade(Object answer) {
      if (answer == null) return 0;
      if (!(answer instanceof Collection<?> given)) {
        throw new IllegalArgumentException("Expected answer collection");
      }
      Set<?> chosen = new HashSet<>(given);
      long right = chosen.stream().filter(correct::contains).count();
      long wrong = chosen.size() - right;
      return points() * Math.max(0, (right - wrong) / (double) correct.size());
    }
  }
  static String normalize(String text) {
    return text.toLowerCase(Locale.ROOT).replace('ё', 'е').trim().replaceAll("\\s+", " ");
  }
  public static final class TextQuestion extends Question {
    private final Set<String> correct;
    public TextQuestion(int id, double points, Set<String> values) {
      super(id, points);
      if (values.isEmpty()) throw new IllegalArgumentException("No correct answers");
      var normalized = new HashSet<String>();
      for (String value : values) normalized.add(normalize(value));
      correct = Set.copyOf(normalized);
    }
    public double grade(Object answer) {
      return answer instanceof String text && correct.contains(normalize(text))
          ? points() : 0;
    }
  }
  public record Grade(double score, double maximum, double percent,
      boolean passed, Map<Integer, Double> details) {
    public Grade { details = Map.copyOf(details); }
  }
  public static Grade gradeTest(List<Question> questions,
      Map<Integer, Object> answers, double threshold) {
    if (threshold < 0 || threshold > 100) throw new IllegalArgumentException("Threshold");
    double score = 0, maximum = 0;
    var details = new LinkedHashMap<Integer, Double>();
    for (var question : questions) {
      if (details.containsKey(question.id())) throw new IllegalArgumentException("Duplicate question");
      double got = question.grade(answers.get(question.id()));
      score += got; maximum += question.points();
      details.put(question.id(), got);
    }
    double percent = maximum == 0 ? 0 : 100 * score / maximum;
    return new Grade(Math.round(score * 100) / 100.0, maximum, round1(percent),
        maximum > 0 && percent >= threshold, details);
  }
  public static boolean validateSnils(String value) {
    if (value == null || !value.matches("(?:[0-9]{11}|[0-9]{3}-[0-9]{3}-[0-9]{3} [0-9]{2})")) return false;
    String digits = value.replaceAll("[^0-9]", "");
    long number = Long.parseLong(digits.substring(0, 9));
    if (number == 0) return false;
    if (number <= 1001998) return true;
    int sum = 0;
    for (int i = 0; i < 9; i++) sum += (digits.charAt(i) - '0') * (9 - i);
    int expected = sum < 100 ? sum : sum % 101;
    if (expected == 100) expected = 0;
    return expected == Integer.parseInt(digits.substring(9));
  }
  public record Person(String lastName, String firstName, String birthDate,
                       String snils, String educationLevel) { }
  public record Program(String title, String kind, int hours) { }
  public enum Status { DRAFT, SIGNED, ISSUED }
  public static final class Document {
    private final String number;
    private final Person person;
    private final Program program;
    private final LocalDate preparedDate;
    private Status status = Status.DRAFT;
    private LocalDate signedDate;
    private LocalDate issueDate;
    private String signature;
    private Document(String number, Person person, Program program, LocalDate day) {
      this.number = number; this.person = person; this.program = program;
      preparedDate = day;
    }
    public String number() { return number; }
    public Status status() { return status; }
    public LocalDate issueDate() { return issueDate; }
    // Неизменяемое содержимое, передаваемое внешнему проверяющему подписи.
    public String signingContent() {
      return number + "|" + preparedDate + "|" + person + "|" + program;
    }
  }
  public record FrdoPayload(String number, String lastName, String firstName,
      String snils, String program, int hours, LocalDate issueDate) { }
  public interface DocumentRegistry {
    String reserve(String kind, int year);
    void recordIssued(FrdoPayload payload);
  }
  public static final class InMemoryRegistry implements DocumentRegistry {
    private final Set<String> numbers = new HashSet<>();
    private final Map<Integer, Integer> sequences = new HashMap<>();
    private final List<FrdoPayload> issued = new ArrayList<>();
    public void importNumber(String number) { numbers.add(number); }
    public int reservedCount() { return numbers.size(); }
    public List<FrdoPayload> issued() { return List.copyOf(issued); }
    public String reserve(String kind, int year) {
      int seq = sequences.getOrDefault(year, 0);
      String number;
      do { number = String.format(Locale.ROOT, "%s-%d-%06d", kind, year, ++seq); }
      while (numbers.contains(number));
      numbers.add(number); sequences.put(year, seq);
      return number;
    }
    public void recordIssued(FrdoPayload payload) { issued.add(payload); }
  }
  @FunctionalInterface
  public interface SignatureVerifier {
    boolean verify(String content, String signature);
  }
  public record Result(boolean ok, String reason, Document document) {
    static Result no(String reason) { return new Result(false, reason, null); }
    static Result yes(Document document) { return new Result(true, "OK", document); }
  }
  public static final class DocumentService {
    private final DocumentRegistry registry;
    private final SignatureVerifier verifier;
    public DocumentService(DocumentRegistry registry, SignatureVerifier verifier) {
      this.registry = registry; this.verifier = verifier;
    }
    public Result prepare(Person person, Program program, Admission admission,
                          Grade finalGrade, LocalDate day) {
      if (person.lastName() == null || person.lastName().isBlank()
          || person.firstName() == null || person.firstName().isBlank()
          || person.birthDate() == null || person.birthDate().isBlank()) {
        return Result.no("Incomplete person");
      }
      if (person.educationLevel() == null || !Set.of("СПО", "ВО", "студент СПО/ВО").contains(person.educationLevel())) {
        return Result.no("Education level");
      }
      if (!validateSnils(person.snils())) return Result.no("Invalid SNILS");
      if (!admission.admitted() || !finalGrade.passed()) return Result.no("Academic debts");
      if (program.kind() == null || !Set.of("ПК", "ПП").contains(program.kind()) || program.hours() <= 0
          || program.title() == null || program.title().isBlank()) return Result.no("Invalid program");
      return Result.yes(new Document(registry.reserve(program.kind(), day.getYear()),
                                     person, program, day));
    }
    public Result sign(Document doc, String signature, LocalDate day) {
      if (doc.status != Status.DRAFT) return Result.no("Not a draft");
      if (day.isBefore(doc.preparedDate)) return Result.no("Signature date");
      if (signature == null || signature.isBlank()
          || !verifier.verify(doc.signingContent(), signature)) return Result.no("Signature rejected");
      doc.signature = signature; doc.signedDate = day; doc.status = Status.SIGNED;
      return Result.yes(doc);
    }
    public Result issue(Document doc, boolean educationConfirmed, LocalDate day) {
      if (doc.status != Status.SIGNED) return Result.no("Not signed");
      if (!educationConfirmed) return Result.no("Education confirmation pending");
      if (day.isBefore(doc.signedDate)) return Result.no("Issue date");
      FrdoPayload payload = new FrdoPayload(doc.number, doc.person.lastName(),
          doc.person.firstName(), doc.person.snils(), doc.program.title(),
          doc.program.hours(), day);
      registry.recordIssued(payload);
      doc.issueDate = day; doc.status = Status.ISSUED;
      return Result.yes(doc);
    }
  }
  public record Listener(int id, String name, List<ModuleProgress> modules, Grade finalGrade) {
    public Listener { modules = List.copyOf(modules); }
  }
  public record ReportRow(int id, String name, double progress, int debts, String status) { }
  public record GroupReport(int listeners, int finished, double averageProgress,
      double completionRate, List<ReportRow> rows, List<ReportRow> atRisk) {
    public GroupReport { rows = List.copyOf(rows); atRisk = List.copyOf(atRisk); }
  }
  public static GroupReport groupReport(List<Listener> group) {
    var rows = new ArrayList<ReportRow>(); var risk = new ArrayList<ReportRow>();
    int finished = 0; double progress = 0;
    for (var listener : group) {
      var admission = checkAdmission(listener.modules());
      boolean complete = admission.admitted() && listener.finalGrade() != null
          && listener.finalGrade().passed();
      String status = complete ? "завершил" : admission.admitted() ? "допущен к ИА" : "обучается";
      if (complete) finished++;
      progress += admission.progress();
      var row = new ReportRow(listener.id(), listener.name(), admission.progress(),
                              admission.debts().size(), status);
      rows.add(row);
      if (row.progress() < 50 && !complete) risk.add(row);
    }
    risk.sort(Comparator.comparingDouble(ReportRow::progress).thenComparing(ReportRow::name));
    return new GroupReport(group.size(), finished,
        group.isEmpty() ? 0 : round1(progress / group.size()),
        group.isEmpty() ? 0 : round1(100.0 * finished / group.size()), rows, risk);
  }
  public static void main(String[] args) {
    var registry = new InMemoryRegistry();
    // Без подключённого криптопровайдера подпись всегда отклоняется.
    var service = new DocumentService(registry, (content, signature) -> false);
    var admission = checkAdmission(List.of(new ModuleProgress("M1", 1, true, 80.0)));
    var grade = gradeTest(List.of(new SingleQuestion(1, 10, "b")), Map.of(1, "b"), 70);
    var result = service.prepare(new Person("Тестовый", "Слушатель", "1990-04-12",
        "112-233-445 95", "ВО"), new Program("Основы Java", "ПК", 72),
        admission, grade, LocalDate.of(2026, 11, 20));
    System.out.println("A1 progress: " + admission.progress());
    System.out.println("A2 percent: " + grade.percent());
    System.out.println("A3 status: " + result.document().status());
    System.out.println("Issue without signature: " + service.issue(result.document(), true,
        LocalDate.of(2026, 11, 20)).ok());
  }
}
