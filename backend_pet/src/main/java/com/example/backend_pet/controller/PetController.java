package com.example.backend_pet.controller;

import com.example.backend_pet.config.JwtUtils;
import com.example.backend_pet.dto.PetRequest;
import com.example.backend_pet.dto.PetResponse;
import com.example.backend_pet.service.PetService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

// userId luôn lấy từ JWT — không nhận từ URL/body để tránh xem/sửa pet của người khác
@RestController
@RequestMapping("/api/pets")
@RequiredArgsConstructor
public class PetController {

    private final PetService petService;
    private final JwtUtils jwtUtils;

    // GET /api/pets - Lấy danh sách pet của người đang đăng nhập
    @GetMapping
    public ResponseEntity<List<PetResponse>> getPets(@RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(petService.getPetsByUser(userId));
    }

    // GET /api/pets/1 - Lấy chi tiết 1 pet
    @GetMapping("/{petId}")
    public ResponseEntity<PetResponse> getPetById(
            @PathVariable Long petId,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        return ResponseEntity.ok(petService.getPetById(petId, userId));
    }

    // POST /api/pets - Thêm pet mới
    @PostMapping
    public ResponseEntity<PetResponse> createPet(
            @RequestBody PetRequest request,
            @RequestHeader("Authorization") String authHeader) {
        request.setUserId(jwtUtils.extractUserIdFromHeader(authHeader));
        return ResponseEntity.ok(petService.createPet(request));
    }

    // PUT /api/pets/1 - Sửa pet
    @PutMapping("/{petId}")
    public ResponseEntity<PetResponse> updatePet(
            @PathVariable Long petId,
            @RequestBody PetRequest request,
            @RequestHeader("Authorization") String authHeader) {
        request.setUserId(jwtUtils.extractUserIdFromHeader(authHeader));
        return ResponseEntity.ok(petService.updatePet(petId, request));
    }

    // DELETE /api/pets/1 - Xóa pet
    @DeleteMapping("/{petId}")
    public ResponseEntity<Void> deletePet(
            @PathVariable Long petId,
            @RequestHeader("Authorization") String authHeader) {
        Long userId = jwtUtils.extractUserIdFromHeader(authHeader);
        petService.deletePet(petId, userId);
        return ResponseEntity.ok().build();
    }
}
