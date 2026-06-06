// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title MicroMarket
 * @dev Upgraded gas-optimized micro-bidding smart contract for the Monad blockchain.
 * Supports autonomous escrow holding, fund verification, and cancellations.
 */
contract MicroMarket {
    
    // Struct representing a bid, matching the upgraded schema requirements
    struct Bid {
        uint256 bidId;
        address merchant;
        string itemName;
        uint256 quantity;
        uint256 price;          // The unit price set in the bid
        uint256 escrowAmount;   // Total MONAD locked in the contract
        bool active;            // Whether the bid is currently active
    }

    // Sequence generator for unique bid identification
    uint256 public nextBidId = 1;

    // Mapping from unique bid ID to Bid structure
    mapping(uint256 => Bid) public bids;

    // Custom errors for gas efficiency
    error InvalidQuantity();
    error InvalidPrice();
    error InvalidItemName();
    error InvalidEscrowAmount();
    error BidNotActive();
    error Unauthorized();
    error TransferFailed();

    // Event emitted when a new bid is successfully logged on-chain
    event BidPlaced(
        uint256 indexed bidId,
        address indexed merchant,
        string itemName,
        uint256 quantity,
        uint256 price,
        uint256 escrowAmount
    );

    // Event emitted when a bid is cancelled and funds are refunded
    event BidCancelled(
        uint256 indexed bidId,
        address indexed merchant,
        uint256 refundAmount
    );

    /**
     * @notice Places a new bid in the micro-market and locks funds in escrow.
     * @dev The value sent must match the price (representing total bid value or unit price).
     * @param _itemName Name/identifier of the item being bid on
     * @param _quantity Quantity of the item
     * @param _price Price offered
     */
    function placeBid(
        string calldata _itemName,
        uint256 _quantity,
        uint256 _price
    ) external payable {
        // Validation checks
        if (_quantity == 0) revert InvalidQuantity();
        if (_price == 0) revert InvalidPrice();
        if (bytes(_itemName).length == 0) revert InvalidItemName();
        
        // Escrow verification: require msg.value to equal the specified price
        if (msg.value != _price) revert InvalidEscrowAmount();

        uint256 bidId = nextBidId;
        
        // Write bid to storage
        bids[bidId] = Bid({
            bidId: bidId,
            merchant: msg.sender,
            itemName: _itemName,
            quantity: _quantity,
            price: _price,
            escrowAmount: msg.value,
            active: true
        });

        // Increment sequence generator for the next bid ID
        unchecked {
            nextBidId = bidId + 1;
        }

        // Emit receipt event
        emit BidPlaced(bidId, msg.sender, _itemName, _quantity, _price, msg.value);
    }

    /**
     * @notice Cancels an active bid and refunds the locked escrow to the merchant.
     * @param _bidId The ID of the bid to cancel
     */
    function cancelBid(uint256 _bidId) external {
        Bid storage bid = bids[_bidId];
        
        if (!bid.active) revert BidNotActive();
        if (bid.merchant != msg.sender) revert Unauthorized();
        
        uint256 refundAmount = bid.escrowAmount;
        
        // Deactivate before transfer to prevent re-entrancy attacks
        bid.active = false;
        bid.escrowAmount = 0;

        // Refund locked funds to merchant
        (bool success, ) = payable(bid.merchant).call{value: refundAmount}("");
        if (!success) revert TransferFailed();

        emit BidCancelled(_bidId, msg.sender, refundAmount);
    }

    /**
     * @notice Fetch bid details by ID
     * @param _bidId The ID of the bid to fetch
     */
    function getBid(uint256 _bidId) external view returns (
        uint256 bidId,
        address merchant,
        string memory itemName,
        uint256 quantity,
        uint256 price,
        uint256 escrowAmount,
        bool active
    ) {
        Bid memory bid = bids[_bidId];
        return (
            bid.bidId, 
            bid.merchant, 
            bid.itemName, 
            bid.quantity, 
            bid.price, 
            bid.escrowAmount, 
            bid.active
        );
    }
}
