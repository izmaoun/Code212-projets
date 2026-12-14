package ma.code212;

import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static ma.code212.Workflow.State.*;
import static org.junit.jupiter.api.Assertions.*;

class WorkflowTest {
    @Test void failedBuildBlocksApproval() {
        assertEquals(TO_FIX, Workflow.build(VERIFYING, "a", "a", null, 1, false));
        assertThrows(ResponseStatusException.class, () -> Workflow.approve(TO_FIX, "a", "a"));
    }

    @Test void successfulBuildAllowsAttestedApproval() {
        assertEquals(VERIFIED, Workflow.build(VERIFYING, "a", "a", null, 2, true));
        assertEquals(DEPLOYING, Workflow.approve(VERIFIED, "a", "a"));
    }

    @Test void differentCommitIsRejected() {
        assertThrows(ResponseStatusException.class, () -> Workflow.build(VERIFYING, "a", "b", null, 2, true));
    }

    @Test void identicalBuildIsIdempotentAfterDeployment() {
        assertEquals(READY, Workflow.build(READY, "a", "a", 2L, 2, true));
        assertThrows(ResponseStatusException.class, () -> Workflow.build(READY, "a", "a", 2L, 2, false));
    }

    @Test void onlyMatchingHealthyDeploymentCanBeLabeled() {
        assertEquals(READY, Workflow.recipe(DEPLOYING, "a", "a", true, true));
        assertDoesNotThrow(() -> Workflow.label(READY));
        assertEquals(DEPLOY_FAILED, Workflow.recipe(DEPLOYING, "a", "b", true, true));
        assertEquals(DEPLOY_FAILED, Workflow.recipe(DEPLOYING, "a", "a", true, false));
        assertThrows(ResponseStatusException.class, () -> Workflow.label(DEPLOY_FAILED));
    }

    @Test void wrongDigestBlocksPromotion() {
        assertThrows(ResponseStatusException.class, () -> Workflow.approve(VERIFIED, "a", "b"));
    }
}
