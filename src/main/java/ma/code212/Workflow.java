package ma.code212;

import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

final class Workflow {
    enum State { VERIFYING, TO_FIX, VERIFIED, DEPLOYING, READY, DEPLOY_FAILED }

    private Workflow() {}

    static State build(State current, String expected, String actual, Long previous, long number, boolean passed) {
        require(expected.equals(actual), "Le SHA du build diffère du SHA soumis");
        State outcome = passed ? State.VERIFIED : State.TO_FIX;
        if (Objects.equals(previous, number)) {
            boolean previousPassed = current != State.TO_FIX;
            require(previousPassed == passed, "Résultat contradictoire pour le même build");
            return current;
        }
        require(current == State.VERIFYING, "Un résultat de build est déjà enregistré");
        return outcome;
    }

    static State approve(State current, String expected, String proposed) {
        require(current == State.VERIFIED, "Seule une version VERIFIED est éligible");
        require(expected != null && expected.equals(proposed), "Digest différent de la provenance");
        return State.DEPLOYING;
    }

    static State recipe(State current, String approved, String running, boolean healthy, boolean analysisPassed) {
        require(current == State.DEPLOYING, "La soumission doit être DEPLOYING");
        return healthy && analysisPassed && Objects.equals(approved, running)
                ? State.READY : State.DEPLOY_FAILED;
    }

    static void label(State current) {
        require(current == State.READY, "Product Label réservé aux versions READY");
    }

    static void require(boolean condition, String reason) {
        if (!condition) throw new ResponseStatusException(HttpStatus.CONFLICT, reason);
    }
}
