package com.acme.orders.api;

import com.acme.orders.service.OrderService;
import com.acme.orders.model.OrderEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public OrderEntity createOrder(@RequestBody OrderEntity req) {
        return orderService.placeOrder(req);
    }

    @GetMapping("/{id}")
    public OrderEntity getOrder(@PathVariable String id) {
        return orderService.findOrder(id);
    }

    @PostMapping("/audit")
    public void auditDynamic(@RequestParam String tableName) {
        orderService.runDynamicAudit(tableName);
    }
}
